-- Tenant-defined role based access control.
--
-- Permissions are capabilities defined by the application code; roles are
-- entirely owned by a restaurant and can be created, renamed, and deleted by
-- its users. Nothing here seeds a role: a restaurant starts with a direct
-- grant for its creator and builds whatever structure fits its operation.
--
-- Apply after 017_revoked_tokens.sql.

BEGIN;

-- Composite FK target so a membership and a role can only be joined when they
-- belong to the same restaurant.
ALTER TABLE restaurant_memberships
    ADD CONSTRAINT restaurant_memberships_id_restaurant_key
    UNIQUE (id, restaurant_id);

CREATE TABLE IF NOT EXISTS roles (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    restaurant_id BIGINT NOT NULL REFERENCES restaurants(id) ON DELETE CASCADE,
    name VARCHAR(80) NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    active BOOLEAN NOT NULL DEFAULT true,
    created_by BIGINT REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT roles_id_restaurant_key UNIQUE (id, restaurant_id)
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_roles_restaurant_name
    ON roles (restaurant_id, lower(name));

CREATE TABLE IF NOT EXISTS role_permissions (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    restaurant_id BIGINT NOT NULL REFERENCES restaurants(id) ON DELETE CASCADE,
    role_id BIGINT NOT NULL,
    permission_key VARCHAR(160) NOT NULL,
    granted_by BIGINT REFERENCES users(id) ON DELETE SET NULL,
    granted_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT role_permissions_role_key UNIQUE (role_id, permission_key),
    CONSTRAINT role_permissions_role_fk
        FOREIGN KEY (role_id, restaurant_id)
        REFERENCES roles(id, restaurant_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_role_permissions_restaurant
    ON role_permissions (restaurant_id);

CREATE TABLE IF NOT EXISTS membership_roles (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    restaurant_id BIGINT NOT NULL REFERENCES restaurants(id) ON DELETE CASCADE,
    membership_id BIGINT NOT NULL,
    role_id BIGINT NOT NULL,
    assigned_by BIGINT REFERENCES users(id) ON DELETE SET NULL,
    assigned_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT membership_roles_membership_role_key UNIQUE (membership_id, role_id),
    CONSTRAINT membership_roles_membership_fk
        FOREIGN KEY (membership_id, restaurant_id)
        REFERENCES restaurant_memberships(id, restaurant_id) ON DELETE CASCADE,
    CONSTRAINT membership_roles_role_fk
        FOREIGN KEY (role_id, restaurant_id)
        REFERENCES roles(id, restaurant_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_membership_roles_role
    ON membership_roles (role_id);

CREATE TABLE IF NOT EXISTS membership_permissions (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    restaurant_id BIGINT NOT NULL REFERENCES restaurants(id) ON DELETE CASCADE,
    membership_id BIGINT NOT NULL,
    permission_key VARCHAR(160) NOT NULL,
    effect VARCHAR(5) NOT NULL CHECK (effect IN ('allow', 'deny')),
    granted_by BIGINT REFERENCES users(id) ON DELETE SET NULL,
    granted_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT membership_permissions_membership_key
        UNIQUE (membership_id, permission_key),
    CONSTRAINT membership_permissions_membership_fk
        FOREIGN KEY (membership_id, restaurant_id)
        REFERENCES restaurant_memberships(id, restaurant_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_membership_permissions_restaurant
    ON membership_permissions (restaurant_id);

-- One-time marker for the migration to RBAC: existing memberships receive a
-- direct grant of the permissions that existed at bootstrap time so a deploy
-- cannot lock a tenant out. New restaurants start empty and are configured by
-- their users.
CREATE TABLE IF NOT EXISTS rbac_state (
    id SMALLINT PRIMARY KEY DEFAULT 1 CHECK (id = 1),
    bootstrap_completed_at TIMESTAMPTZ
);

INSERT INTO rbac_state (id) VALUES (1) ON CONFLICT (id) DO NOTHING;

-- Tenant isolation for every RBAC table.
DO $$
DECLARE
    table_name TEXT;
BEGIN
    FOREACH table_name IN ARRAY ARRAY[
        'roles', 'role_permissions', 'membership_roles', 'membership_permissions'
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

-- Membership administration needs to read the other members of the selected
-- restaurant. The selected restaurant is still the only tenant in scope.
DROP POLICY IF EXISTS tenant_isolation ON restaurant_memberships;
CREATE POLICY tenant_isolation ON restaurant_memberships
    USING (
        user_id = app_current_user_id()
        OR restaurant_id = app_current_restaurant_id()
        OR app_rls_bypassed()
    )
    WITH CHECK (
        user_id = app_current_user_id()
        OR restaurant_id = app_current_restaurant_id()
        OR app_rls_bypassed()
    );

DROP POLICY IF EXISTS tenant_isolation ON users;
CREATE POLICY tenant_isolation ON users
    USING (
        external_id = app_current_external_user_id()
        OR id = app_current_user_id()
        OR app_rls_bypassed()
        OR EXISTS (
            SELECT 1 FROM restaurant_memberships membership
            WHERE membership.user_id = users.id
              AND membership.restaurant_id = app_current_restaurant_id()
              AND membership.active = true
        )
    )
    WITH CHECK (
        external_id = app_current_external_user_id()
        OR id = app_current_user_id()
        OR app_rls_bypassed()
    );

-- Assignment changes are security events, so they use the same audit path as
-- the rest of the tenant data.
DO $$
DECLARE
    table_name TEXT;
BEGIN
    FOREACH table_name IN ARRAY ARRAY[
        'roles', 'role_permissions', 'membership_roles', 'membership_permissions'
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
