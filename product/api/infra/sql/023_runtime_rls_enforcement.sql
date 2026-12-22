-- Make row-level security a hard boundary for the runtime database role.
--
-- 1. The app.bypass_rls flag is honored only for privileged roles. The runtime
--    role can set the GUC but it has no effect, so no application query can
--    opt out of RLS.
-- 2. Members may update their own restaurant (onboarding projects its name).
-- 3. A few operations must legitimately cross tenants before a tenant context
--    exists (signup, email login, public restaurant list, RBAC bootstrap,
--    scheduled checklist scan). They run through narrow SECURITY DEFINER
--    functions owned by the migration role instead of disabling RLS.

BEGIN;

CREATE OR REPLACE FUNCTION app_rls_bypassed()
RETURNS BOOLEAN
LANGUAGE SQL
STABLE
AS $$
    SELECT COALESCE(current_setting('app.bypass_rls', true) = 'on', false)
        AND EXISTS (
            SELECT 1
            FROM pg_roles
            WHERE rolname = current_user
              AND (rolsuper OR rolbypassrls)
        );
$$;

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
    WITH CHECK (
        app_rls_bypassed() OR EXISTS (
            SELECT 1 FROM restaurant_memberships membership
            WHERE membership.restaurant_id = restaurants.id
              AND membership.user_id = app_current_user_id()
              AND membership.active = true
        )
    );

CREATE OR REPLACE FUNCTION auth_find_user(p_identifier text)
RETURNS TABLE (
    id BIGINT,
    external_id VARCHAR(255),
    email VARCHAR(254),
    display_name VARCHAR(180),
    password_hash TEXT,
    active BOOLEAN
)
LANGUAGE SQL
STABLE
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
    SELECT u.id, u.external_id, u.email, u.display_name, u.password_hash, u.active
    FROM users u
    WHERE lower(u.email) = lower(p_identifier) OR u.external_id = p_identifier
    ORDER BY CASE WHEN lower(u.email) = lower(p_identifier) THEN 0 ELSE 1 END
    LIMIT 1;
$$;

CREATE OR REPLACE FUNCTION auth_list_named_restaurants()
RETURNS TABLE (id BIGINT, name VARCHAR)
LANGUAGE SQL
STABLE
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
    SELECT r.id, r.name
    FROM restaurants r
    WHERE btrim(r.name) <> ''
    ORDER BY r.name;
$$;

CREATE OR REPLACE FUNCTION auth_create_account(
    p_email text,
    p_display_name text,
    p_password_hash text,
    p_permission_keys text[]
)
RETURNS TABLE (user_id BIGINT, restaurant_id BIGINT, membership_id BIGINT)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_user_id BIGINT;
    v_restaurant_id BIGINT;
    v_membership_id BIGINT;
BEGIN
    IF EXISTS (
        SELECT 1 FROM users
        WHERE lower(email) = lower(p_email) OR external_id = p_email
    ) THEN
        RAISE EXCEPTION 'An account with that email already exists'
            USING ERRCODE = '23505';
    END IF;

    INSERT INTO users (external_id, email, display_name, password_hash)
    VALUES (p_email, p_email, p_display_name, p_password_hash)
    RETURNING id INTO v_user_id;

    INSERT INTO restaurants (name) VALUES ('')
    RETURNING id INTO v_restaurant_id;

    INSERT INTO restaurant_memberships (user_id, restaurant_id, role)
    VALUES (v_user_id, v_restaurant_id, 'manager')
    RETURNING id INTO v_membership_id;

    IF p_permission_keys IS NOT NULL THEN
        INSERT INTO membership_permissions
            (restaurant_id, membership_id, permission_key, effect, granted_by)
        SELECT v_restaurant_id, v_membership_id, permission_key, 'allow', v_user_id
        FROM unnest(p_permission_keys) AS permission_key;
    END IF;

    RETURN QUERY SELECT v_user_id, v_restaurant_id, v_membership_id;
END;
$$;

CREATE OR REPLACE FUNCTION rbac_bootstrap(p_permission_keys text[])
RETURNS BOOLEAN
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM rbac_state
        WHERE id = 1 AND bootstrap_completed_at IS NOT NULL
    ) THEN
        RETURN false;
    END IF;

    IF p_permission_keys IS NOT NULL THEN
        INSERT INTO membership_permissions
            (restaurant_id, membership_id, permission_key, effect)
        SELECT m.restaurant_id, m.id, permission_key, 'allow'
        FROM restaurant_memberships m
        CROSS JOIN unnest(p_permission_keys) AS permission_key
        WHERE m.active = true
        ON CONFLICT (membership_id, permission_key) DO NOTHING;
    END IF;

    UPDATE rbac_state SET bootstrap_completed_at = now() WHERE id = 1;
    RETURN true;
END;
$$;

CREATE OR REPLACE FUNCTION checklist_due_definitions()
RETURNS TABLE (id BIGINT, restaurant_id BIGINT, version INTEGER, definition JSONB)
LANGUAGE SQL
STABLE
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
    SELECT d.id, d.restaurant_id, d.version, d.definition
    FROM checklist_definitions d
    WHERE d.active = true
      AND jsonb_array_length(
          COALESCE(d.definition->'activation'->'schedules', '[]'::jsonb)
      ) > 0;
$$;

REVOKE ALL ON FUNCTION auth_find_user(text) FROM PUBLIC;
REVOKE ALL ON FUNCTION auth_list_named_restaurants() FROM PUBLIC;
REVOKE ALL ON FUNCTION auth_create_account(text, text, text, text[]) FROM PUBLIC;
REVOKE ALL ON FUNCTION rbac_bootstrap(text[]) FROM PUBLIC;
REVOKE ALL ON FUNCTION checklist_due_definitions() FROM PUBLIC;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'chefvision_app') THEN
        GRANT EXECUTE ON FUNCTION auth_find_user(text) TO chefvision_app;
        GRANT EXECUTE ON FUNCTION auth_list_named_restaurants() TO chefvision_app;
        GRANT EXECUTE ON FUNCTION auth_create_account(text, text, text, text[]) TO chefvision_app;
        GRANT EXECUTE ON FUNCTION rbac_bootstrap(text[]) TO chefvision_app;
        GRANT EXECUTE ON FUNCTION checklist_due_definitions() TO chefvision_app;
    END IF;
END;
$$;

COMMIT;
