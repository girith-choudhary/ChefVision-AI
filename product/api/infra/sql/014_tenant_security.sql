-- Tenant identity, request audit fields, and row-level security.
-- Apply after 013_schema_reconciliation.sql.

BEGIN;

CREATE TABLE IF NOT EXISTS users (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    external_id VARCHAR(255) NOT NULL UNIQUE,
    email VARCHAR(254),
    display_name VARCHAR(180) NOT NULL DEFAULT '',
    active BOOLEAN NOT NULL DEFAULT true,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS restaurant_memberships (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    restaurant_id BIGINT NOT NULL REFERENCES restaurants(id) ON DELETE CASCADE,
    role VARCHAR(40) NOT NULL DEFAULT 'member',
    active BOOLEAN NOT NULL DEFAULT true,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (user_id, restaurant_id)
);

CREATE INDEX IF NOT EXISTS idx_restaurant_memberships_user
    ON restaurant_memberships(user_id, active);
CREATE INDEX IF NOT EXISTS idx_restaurant_memberships_restaurant
    ON restaurant_memberships(restaurant_id, active);

ALTER TABLE audit_log
    ADD COLUMN IF NOT EXISTS restaurant_id BIGINT REFERENCES restaurants(id),
    ADD COLUMN IF NOT EXISTS user_id BIGINT REFERENCES users(id),
    ADD COLUMN IF NOT EXISTS request_id VARCHAR(64),
    ADD COLUMN IF NOT EXISTS actor_external_id VARCHAR(255),
    ADD COLUMN IF NOT EXISTS authorization_outcome VARCHAR(24),
    ADD COLUMN IF NOT EXISTS reason TEXT,
    ADD COLUMN IF NOT EXISTS source_ip INET,
    ADD COLUMN IF NOT EXISTS user_agent TEXT;

CREATE INDEX IF NOT EXISTS idx_audit_log_restaurant_time
    ON audit_log(restaurant_id, changed_at DESC);
CREATE INDEX IF NOT EXISTS idx_audit_log_user_time
    ON audit_log(user_id, changed_at DESC);
CREATE INDEX IF NOT EXISTS idx_audit_log_request
    ON audit_log(request_id);

CREATE OR REPLACE FUNCTION app_current_restaurant_id()
RETURNS BIGINT
LANGUAGE SQL
STABLE
AS $$
    SELECT NULLIF(current_setting('app.restaurant_id', true), '')::BIGINT;
$$;

CREATE OR REPLACE FUNCTION app_current_user_id()
RETURNS BIGINT
LANGUAGE SQL
STABLE
AS $$
    SELECT NULLIF(current_setting('app.user_id', true), '')::BIGINT;
$$;

CREATE OR REPLACE FUNCTION app_current_external_user_id()
RETURNS TEXT
LANGUAGE SQL
STABLE
AS $$
    SELECT NULLIF(current_setting('app.external_user_id', true), '');
$$;

CREATE OR REPLACE FUNCTION app_current_request_id()
RETURNS TEXT
LANGUAGE SQL
STABLE
AS $$
    SELECT NULLIF(current_setting('app.request_id', true), '');
$$;

CREATE OR REPLACE FUNCTION app_rls_bypassed()
RETURNS BOOLEAN
LANGUAGE SQL
STABLE
AS $$
    SELECT COALESCE(current_setting('app.bypass_rls', true) = 'on', false);
$$;

CREATE OR REPLACE FUNCTION audit_record_change()
RETURNS TRIGGER AS $$
BEGIN
    INSERT INTO audit_log (
        table_name, record_id, action, old_data, new_data,
        restaurant_id, user_id, request_id, actor_external_id
    )
    VALUES (
        TG_TABLE_NAME,
        COALESCE(NEW.id, OLD.id),
        TG_OP,
        to_jsonb(OLD),
        to_jsonb(NEW),
        app_current_restaurant_id(),
        app_current_user_id(),
        app_current_request_id(),
        app_current_external_user_id()
    );
    RETURN COALESCE(NEW, OLD);
END;
$$ LANGUAGE plpgsql;

ALTER TABLE users ENABLE ROW LEVEL SECURITY;
ALTER TABLE users FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_isolation ON users;
CREATE POLICY tenant_isolation ON users
    USING (
        external_id = app_current_external_user_id()
        OR id = app_current_user_id()
        OR app_rls_bypassed()
    )
    WITH CHECK (
        external_id = app_current_external_user_id()
        OR id = app_current_user_id()
        OR app_rls_bypassed()
    );

ALTER TABLE restaurant_memberships ENABLE ROW LEVEL SECURITY;
ALTER TABLE restaurant_memberships FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_isolation ON restaurant_memberships;
CREATE POLICY tenant_isolation ON restaurant_memberships
    USING (user_id = app_current_user_id() OR app_rls_bypassed())
    WITH CHECK (user_id = app_current_user_id() OR app_rls_bypassed());

ALTER TABLE restaurants ENABLE ROW LEVEL SECURITY;
ALTER TABLE restaurants FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_isolation ON restaurants;
CREATE POLICY tenant_isolation ON restaurants
    USING (
        app_rls_bypassed() OR EXISTS (
            SELECT 1 FROM restaurant_memberships membership
            WHERE membership.restaurant_id = restaurants.id
              AND membership.user_id = app_current_user_id()
              AND membership.active = true
        )
    )
    WITH CHECK (app_rls_bypassed());

ALTER TABLE audit_log ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_log FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_read ON audit_log;
DROP POLICY IF EXISTS service_insert ON audit_log;
CREATE POLICY tenant_read ON audit_log
    FOR SELECT
    USING (restaurant_id = app_current_restaurant_id() OR app_rls_bypassed());
CREATE POLICY service_insert ON audit_log
    FOR INSERT
    WITH CHECK (true);

DO $$
DECLARE
    table_name TEXT;
BEGIN
    FOREACH table_name IN ARRAY ARRAY[
        'accounting_categories', 'agent_events', 'agent_runs', 'agent_schedules',
        'ai_conversations', 'bill_payments', 'customer_receipts', 'employees',
        'inventory_checklist_runs', 'inventory_checklist_templates',
        'inventory_counts', 'inventory_equipment', 'invoices', 'item_costs',
        'item_stock', 'item_transactions', 'labor_import_batches',
        'purchase_orders', 'recipes', 'restaurant_timings', 'shifts',
        'supplier_contracts', 'suppliers', 'team_announcements', 'uploaded_documents'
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

DO $$
DECLARE
    spec RECORD;
BEGIN
    FOR spec IN
        SELECT * FROM (VALUES
            ('recipe_items', 'recipe_id', 'recipes'),
            ('purchase_order_items', 'purchase_order_id', 'purchase_orders'),
            ('invoice_items', 'invoice_id', 'invoices'),
            ('supplier_contract_items', 'supplier_contract_id', 'supplier_contracts'),
            ('inventory_count_lines', 'inventory_count_id', 'inventory_counts'),
            ('customer_receipt_items', 'customer_receipt_id', 'customer_receipts'),
            ('timesheets', 'employee_id', 'employees'),
            ('employee_schedules', 'employee_id', 'employees'),
            ('announcement_acknowledgments', 'announcement_id', 'team_announcements'),
            ('inventory_checklist_template_items', 'template_id', 'inventory_checklist_templates'),
            ('inventory_checklist_results', 'checklist_run_id', 'inventory_checklist_runs'),
            ('inventory_corrective_actions', 'checklist_run_id', 'inventory_checklist_runs'),
            ('inventory_equipment_contracts', 'equipment_id', 'inventory_equipment'),
            ('inventory_equipment_temperature_logs', 'equipment_id', 'inventory_equipment'),
            ('inventory_equipment_maintenance_schedules', 'equipment_id', 'inventory_equipment'),
            ('inventory_equipment_work_orders', 'equipment_id', 'inventory_equipment'),
            ('ai_messages', 'conversation_id', 'ai_conversations'),
            ('ai_traces', 'conversation_id', 'ai_conversations'),
            ('ai_artifacts', 'conversation_id', 'ai_conversations')
        ) AS parent_tables(child_table, child_column, parent_table)
    LOOP
        EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', spec.child_table);
        EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY', spec.child_table);
        EXECUTE format('DROP POLICY IF EXISTS tenant_isolation ON %I', spec.child_table);
        EXECUTE format(
            'CREATE POLICY tenant_isolation ON %I USING ('
            'app_rls_bypassed() OR EXISTS ('
            'SELECT 1 FROM %I parent WHERE parent.id = %I.%I'
            ' AND parent.restaurant_id = app_current_restaurant_id())) '
            'WITH CHECK ('
            'app_rls_bypassed() OR EXISTS ('
            'SELECT 1 FROM %I parent WHERE parent.id = %I.%I'
            ' AND parent.restaurant_id = app_current_restaurant_id()))',
            spec.child_table,
            spec.parent_table, spec.child_table, spec.child_column,
            spec.parent_table, spec.child_table, spec.child_column
        );
    END LOOP;
END;
$$;

DO $$
BEGIN
    IF to_regclass('public.accounting_exports') IS NOT NULL THEN
        ALTER TABLE accounting_exports ENABLE ROW LEVEL SECURITY;
        ALTER TABLE accounting_exports FORCE ROW LEVEL SECURITY;
        DROP POLICY IF EXISTS tenant_isolation ON accounting_exports;
        CREATE POLICY tenant_isolation ON accounting_exports
            USING (
                app_rls_bypassed()
                OR EXISTS (
                    SELECT 1 FROM invoices i
                    WHERE i.id = accounting_exports.invoice_id
                      AND i.restaurant_id = app_current_restaurant_id()
                )
                OR EXISTS (
                    SELECT 1 FROM purchase_orders po
                    WHERE po.id = accounting_exports.purchase_order_id
                      AND po.restaurant_id = app_current_restaurant_id()
                )
            )
            WITH CHECK (
                app_rls_bypassed()
                OR EXISTS (
                    SELECT 1 FROM invoices i
                    WHERE i.id = accounting_exports.invoice_id
                      AND i.restaurant_id = app_current_restaurant_id()
                )
                OR EXISTS (
                    SELECT 1 FROM purchase_orders po
                    WHERE po.id = accounting_exports.purchase_order_id
                      AND po.restaurant_id = app_current_restaurant_id()
                )
            );
    END IF;
END;
$$;

DO $$
BEGIN
    IF to_regclass('public.ai_scores') IS NOT NULL THEN
        ALTER TABLE ai_scores ENABLE ROW LEVEL SECURITY;
        ALTER TABLE ai_scores FORCE ROW LEVEL SECURITY;
        DROP POLICY IF EXISTS tenant_isolation ON ai_scores;
        CREATE POLICY tenant_isolation ON ai_scores
            USING (
                app_rls_bypassed() OR EXISTS (
                    SELECT 1 FROM ai_traces t
                    JOIN ai_conversations c ON c.id = t.conversation_id
                    WHERE t.id = ai_scores.trace_id
                      AND c.restaurant_id = app_current_restaurant_id()
                )
            )
            WITH CHECK (
                app_rls_bypassed() OR EXISTS (
                    SELECT 1 FROM ai_traces t
                    JOIN ai_conversations c ON c.id = t.conversation_id
                    WHERE t.id = ai_scores.trace_id
                      AND c.restaurant_id = app_current_restaurant_id()
                )
            );
    END IF;

    IF to_regclass('public.ai_spans') IS NOT NULL THEN
        ALTER TABLE ai_spans ENABLE ROW LEVEL SECURITY;
        ALTER TABLE ai_spans FORCE ROW LEVEL SECURITY;
        DROP POLICY IF EXISTS tenant_isolation ON ai_spans;
        CREATE POLICY tenant_isolation ON ai_spans
            USING (
                app_rls_bypassed() OR EXISTS (
                    SELECT 1 FROM ai_traces t
                    JOIN ai_conversations c ON c.id = t.conversation_id
                    WHERE t.id = ai_spans.trace_id
                      AND c.restaurant_id = app_current_restaurant_id()
                )
            )
            WITH CHECK (
                app_rls_bypassed() OR EXISTS (
                    SELECT 1 FROM ai_traces t
                    JOIN ai_conversations c ON c.id = t.conversation_id
                    WHERE t.id = ai_spans.trace_id
                      AND c.restaurant_id = app_current_restaurant_id()
                )
            );
    END IF;

    IF to_regclass('public.ai_artifact_versions') IS NOT NULL THEN
        ALTER TABLE ai_artifact_versions ENABLE ROW LEVEL SECURITY;
        ALTER TABLE ai_artifact_versions FORCE ROW LEVEL SECURITY;
        DROP POLICY IF EXISTS tenant_isolation ON ai_artifact_versions;
        CREATE POLICY tenant_isolation ON ai_artifact_versions
            USING (
                app_rls_bypassed() OR EXISTS (
                    SELECT 1 FROM ai_artifacts a
                    JOIN ai_conversations c ON c.id = a.conversation_id
                    WHERE a.id = ai_artifact_versions.artifact_id
                      AND c.restaurant_id = app_current_restaurant_id()
                )
            )
            WITH CHECK (
                app_rls_bypassed() OR EXISTS (
                    SELECT 1 FROM ai_artifacts a
                    JOIN ai_conversations c ON c.id = a.conversation_id
                    WHERE a.id = ai_artifact_versions.artifact_id
                      AND c.restaurant_id = app_current_restaurant_id()
                )
            );
    END IF;
END;
$$;

-- Add audit coverage to every table with an id column. audit_log is excluded
-- to prevent recursive auditing of audit records.
DO $$
DECLARE
    target RECORD;
BEGIN
    IF to_regprocedure('audit_record_change()') IS NULL THEN
        RAISE NOTICE 'audit_record_change() is absent; apply 013 before audit triggers';
        RETURN;
    END IF;

    FOR target IN
        SELECT c.relname AS table_name
        FROM pg_class c
        JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = 'public'
          AND c.relkind = 'r'
          AND c.relname <> 'audit_log'
          AND EXISTS (
              SELECT 1 FROM information_schema.columns col
              WHERE col.table_schema = 'public'
                AND col.table_name = c.relname
                AND col.column_name = 'id'
          )
        ORDER BY c.relname
    LOOP
        IF NOT EXISTS (
            SELECT 1 FROM pg_trigger
            WHERE tgname = target.table_name || '_audit'
              AND NOT tgisinternal
        ) THEN
            EXECUTE format(
                'CREATE TRIGGER %I AFTER INSERT OR UPDATE OR DELETE ON %I '
                'FOR EACH ROW EXECUTE FUNCTION audit_record_change()',
                target.table_name || '_audit', target.table_name
            );
        END IF;
    END LOOP;
END;
$$;

COMMIT;
