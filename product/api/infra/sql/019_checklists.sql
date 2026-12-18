-- Checklist workflow definitions, assignments, and runs.
--
-- A checklist is a versioned JSON document (schema_version 1) stored in
-- checklist_definitions.definition. A run copies the document when it starts,
-- so editing a template never changes an in-flight run.
--
-- Apply after 018_rbac.sql.

BEGIN;

CREATE TABLE IF NOT EXISTS checklist_definitions (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    restaurant_id BIGINT NOT NULL REFERENCES restaurants(id) ON DELETE CASCADE,
    name VARCHAR(200) NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    definition JSONB NOT NULL,
    schema_version INTEGER NOT NULL DEFAULT 1,
    version INTEGER NOT NULL DEFAULT 1,
    active BOOLEAN NOT NULL DEFAULT true,
    created_by BIGINT REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT checklist_definitions_id_restaurant_key UNIQUE (id, restaurant_id)
);

CREATE INDEX IF NOT EXISTS idx_checklist_definitions_restaurant
    ON checklist_definitions (restaurant_id, active);

CREATE TABLE IF NOT EXISTS checklist_assignments (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    restaurant_id BIGINT NOT NULL REFERENCES restaurants(id) ON DELETE CASCADE,
    definition_id BIGINT NOT NULL,
    scope VARCHAR(16) NOT NULL CHECK (scope IN ('restaurant', 'role', 'membership')),
    role_id BIGINT,
    membership_id BIGINT,
    created_by BIGINT REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT checklist_assignments_definition_fk
        FOREIGN KEY (definition_id, restaurant_id)
        REFERENCES checklist_definitions(id, restaurant_id) ON DELETE CASCADE,
    CONSTRAINT checklist_assignments_role_fk
        FOREIGN KEY (role_id, restaurant_id)
        REFERENCES roles(id, restaurant_id) ON DELETE CASCADE,
    CONSTRAINT checklist_assignments_membership_fk
        FOREIGN KEY (membership_id, restaurant_id)
        REFERENCES restaurant_memberships(id, restaurant_id) ON DELETE CASCADE,
    CONSTRAINT checklist_assignments_scope_target CHECK (
        (scope = 'restaurant' AND role_id IS NULL AND membership_id IS NULL)
        OR (scope = 'role' AND role_id IS NOT NULL AND membership_id IS NULL)
        OR (scope = 'membership' AND role_id IS NULL AND membership_id IS NOT NULL)
    )
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_checklist_assignments_restaurant_scope
    ON checklist_assignments (definition_id) WHERE scope = 'restaurant';
CREATE UNIQUE INDEX IF NOT EXISTS idx_checklist_assignments_role_scope
    ON checklist_assignments (definition_id, role_id) WHERE scope = 'role';
CREATE UNIQUE INDEX IF NOT EXISTS idx_checklist_assignments_membership_scope
    ON checklist_assignments (definition_id, membership_id) WHERE scope = 'membership';
CREATE INDEX IF NOT EXISTS idx_checklist_assignments_restaurant
    ON checklist_assignments (restaurant_id);

CREATE TABLE IF NOT EXISTS checklist_runs (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    restaurant_id BIGINT NOT NULL REFERENCES restaurants(id) ON DELETE CASCADE,
    definition_id BIGINT NOT NULL,
    definition_version INTEGER NOT NULL,
    definition_snapshot JSONB NOT NULL,
    status VARCHAR(16) NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'in_progress', 'completed', 'cancelled')),
    assignment_scope VARCHAR(16) NOT NULL
        CHECK (assignment_scope IN ('restaurant', 'role', 'membership')),
    assigned_role_id BIGINT REFERENCES roles(id) ON DELETE SET NULL,
    assigned_membership_id BIGINT REFERENCES restaurant_memberships(id) ON DELETE SET NULL,
    started_by BIGINT REFERENCES users(id) ON DELETE SET NULL,
    trigger_source VARCHAR(16) NOT NULL DEFAULT 'manual'
        CHECK (trigger_source IN ('manual', 'schedule', 'event', 'assignment')),
    trigger_detail JSONB NOT NULL DEFAULT '{}'::jsonb,
    started_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT checklist_runs_id_restaurant_key UNIQUE (id, restaurant_id),
    CONSTRAINT checklist_runs_definition_fk
        FOREIGN KEY (definition_id, restaurant_id)
        REFERENCES checklist_definitions(id, restaurant_id) ON DELETE CASCADE,
    -- A deleted role or membership clears its column, so allow a null target
    -- but never both targets at once.
    CONSTRAINT checklist_runs_assignment_target CHECK (
        (assignment_scope = 'restaurant'
            AND assigned_role_id IS NULL AND assigned_membership_id IS NULL)
        OR (assignment_scope = 'role' AND assigned_membership_id IS NULL)
        OR (assignment_scope = 'membership' AND assigned_role_id IS NULL)
    )
);

CREATE INDEX IF NOT EXISTS idx_checklist_runs_restaurant_status
    ON checklist_runs (restaurant_id, status);
CREATE INDEX IF NOT EXISTS idx_checklist_runs_definition
    ON checklist_runs (definition_id);
CREATE INDEX IF NOT EXISTS idx_checklist_runs_membership
    ON checklist_runs (assigned_membership_id);
CREATE INDEX IF NOT EXISTS idx_checklist_runs_role
    ON checklist_runs (assigned_role_id);

CREATE TABLE IF NOT EXISTS checklist_step_runs (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    restaurant_id BIGINT NOT NULL REFERENCES restaurants(id) ON DELETE CASCADE,
    run_id BIGINT NOT NULL,
    step_id VARCHAR(120) NOT NULL,
    position INTEGER NOT NULL DEFAULT 0,
    status VARCHAR(16) NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'in_progress', 'completed', 'skipped')),
    assignee_scope VARCHAR(16)
        CHECK (assignee_scope IN ('restaurant', 'role', 'membership')),
    assignee_role_id BIGINT REFERENCES roles(id) ON DELETE SET NULL,
    assignee_membership_id BIGINT REFERENCES restaurant_memberships(id) ON DELETE SET NULL,
    responses JSONB NOT NULL DEFAULT '{}'::jsonb,
    action_result JSONB,
    completed_by BIGINT REFERENCES users(id) ON DELETE SET NULL,
    completed_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT checklist_step_runs_run_step_key UNIQUE (run_id, step_id),
    CONSTRAINT checklist_step_runs_run_fk
        FOREIGN KEY (run_id, restaurant_id)
        REFERENCES checklist_runs(id, restaurant_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_checklist_step_runs_run
    ON checklist_step_runs (run_id, position);
CREATE INDEX IF NOT EXISTS idx_checklist_step_runs_restaurant
    ON checklist_step_runs (restaurant_id);
CREATE INDEX IF NOT EXISTS idx_checklist_step_runs_membership
    ON checklist_step_runs (assignee_membership_id);
CREATE INDEX IF NOT EXISTS idx_checklist_step_runs_role
    ON checklist_step_runs (assignee_role_id);

-- Tenant isolation for every checklist table.
DO $$
DECLARE
    table_name TEXT;
BEGIN
    FOREACH table_name IN ARRAY ARRAY[
        'checklist_definitions',
        'checklist_assignments',
        'checklist_runs',
        'checklist_step_runs'
    ]
    LOOP
        EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', table_name);
        EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY', table_name);
        EXECUTE format('DROP POLICY IF EXISTS tenant_isolation ON %I', table_name);
        EXECUTE format(
            'CREATE POLICY tenant_isolation ON %I '
            'USING (restaurant_id = app_current_restaurant_id() OR app_rls_bypassed()) '
            'WITH CHECK (restaurant_id = app_current_restaurant_id() OR app_rls_bypassed())',
            table_name
        );
    END LOOP;
END;
$$;

-- Definition edits, assignment changes, and run progress are tenant data and
-- use the shared audit path.
DO $$
DECLARE
    table_name TEXT;
BEGIN
    FOREACH table_name IN ARRAY ARRAY[
        'checklist_definitions',
        'checklist_assignments',
        'checklist_runs',
        'checklist_step_runs'
    ]
    LOOP
        EXECUTE format('DROP TRIGGER IF EXISTS audit_changes ON %I', table_name);
        EXECUTE format(
            'CREATE TRIGGER audit_changes AFTER INSERT OR UPDATE OR DELETE ON %I '
            'FOR EACH ROW EXECUTE FUNCTION audit_record_change()',
            table_name
        );
    END LOOP;
END;
$$;

COMMIT;
