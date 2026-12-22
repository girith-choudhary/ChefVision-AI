-- Resolve a user and their restaurant membership in one query.
--
-- For now a user belongs to one restaurant. The lookup is a SECURITY DEFINER
-- function because restaurant_memberships is protected by an RLS policy that
-- needs app.user_id, which is only known after resolving the user row.

BEGIN;

CREATE OR REPLACE FUNCTION auth_resolve_context(p_external_user_id text)
RETURNS TABLE (
    user_id BIGINT,
    restaurant_id BIGINT,
    membership_id BIGINT
)
LANGUAGE SQL
STABLE
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
    SELECT u.id, m.restaurant_id, m.id
    FROM users u
    LEFT JOIN restaurant_memberships m
      ON m.user_id = u.id
     AND m.active = true
    WHERE u.external_id = p_external_user_id
      AND u.active = true
    ORDER BY m.restaurant_id
    LIMIT 1;
$$;

REVOKE ALL ON FUNCTION auth_resolve_context(text) FROM PUBLIC;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'chefvision_app') THEN
        GRANT EXECUTE ON FUNCTION auth_resolve_context(text) TO chefvision_app;
    END IF;
END;
$$;

COMMIT;
