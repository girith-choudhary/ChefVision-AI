-- The users row is the source of truth for identity.
--
-- Access tokens are minted by this API, so the JWT `sub` is the user's id and
-- the redundant users.external_id column (and app.external_user_id GUC) go
-- away. Everything that needs the identity uses users.id.

BEGIN;

DROP FUNCTION IF EXISTS auth_find_user(text);

CREATE FUNCTION auth_find_user(p_email text)
RETURNS TABLE (
    id BIGINT,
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
    SELECT u.id, u.email, u.display_name, u.password_hash, u.active
    FROM users u
    WHERE lower(u.email) = lower(p_email)
    LIMIT 1;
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
    IF EXISTS (SELECT 1 FROM users WHERE lower(email) = lower(p_email)) THEN
        RAISE EXCEPTION 'An account with that email already exists'
            USING ERRCODE = '23505';
    END IF;

    INSERT INTO users (email, display_name, password_hash)
    VALUES (lower(p_email), p_display_name, p_password_hash)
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

DROP FUNCTION IF EXISTS auth_resolve_context(text);

DROP POLICY IF EXISTS tenant_isolation ON users;
CREATE POLICY tenant_isolation ON users
    USING (
        id = app_current_user_id()
        OR app_rls_bypassed()
        OR EXISTS (
            SELECT 1 FROM restaurant_memberships membership
            WHERE membership.user_id = users.id
              AND membership.restaurant_id = app_current_restaurant_id()
              AND membership.active = true
        )
    )
    WITH CHECK (
        id = app_current_user_id()
        OR app_rls_bypassed()
    );

CREATE OR REPLACE FUNCTION audit_record_change()
RETURNS TRIGGER AS $$
BEGIN
    INSERT INTO audit_log (
        table_name, record_id, action, old_data, new_data,
        restaurant_id, user_id, request_id
    )
    VALUES (
        TG_TABLE_NAME,
        COALESCE(NEW.id, OLD.id)::text,
        TG_OP,
        to_jsonb(OLD),
        to_jsonb(NEW),
        app_current_restaurant_id(),
        app_current_user_id(),
        app_current_request_id()
    );
    RETURN COALESCE(NEW, OLD);
END;
$$ LANGUAGE plpgsql;

ALTER TABLE audit_log DROP COLUMN IF EXISTS actor_external_id;
ALTER TABLE users DROP COLUMN IF EXISTS external_id;
DROP FUNCTION IF EXISTS app_current_external_user_id();

REVOKE ALL ON FUNCTION auth_find_user(text) FROM PUBLIC;
REVOKE ALL ON FUNCTION auth_create_account(text, text, text, text[]) FROM PUBLIC;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'chefvision_app') THEN
        GRANT EXECUTE ON FUNCTION auth_find_user(text) TO chefvision_app;
        GRANT EXECUTE ON FUNCTION auth_create_account(text, text, text, text[]) TO chefvision_app;
    END IF;
END;
$$;

COMMIT;
