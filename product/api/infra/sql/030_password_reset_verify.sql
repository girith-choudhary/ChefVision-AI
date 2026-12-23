-- Read-only verification of a password-reset code so the reset page can
-- authenticate an emailed link before showing the password form.
--
-- Apply after 029_user_sessions.sql.

BEGIN;

CREATE OR REPLACE FUNCTION auth_verify_password_reset(p_code_hash text)
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
    SELECT EXISTS (
        SELECT 1
        FROM user_sessions s
        JOIN users u ON u.id = s.user_id AND u.active = true
        WHERE s.event = 'password_reset'
          AND s.token_hash = p_code_hash
          AND s.expires_at > CURRENT_TIMESTAMP
          AND s.id = (
              SELECT max(latest.id)
              FROM user_sessions latest
              WHERE latest.user_id = s.user_id
                AND latest.event = 'password_reset'
          )
          AND NOT EXISTS (
              SELECT 1 FROM user_sessions consumed WHERE consumed.parent_id = s.id
          )
    );
$$;

REVOKE ALL ON FUNCTION auth_verify_password_reset(text) FROM PUBLIC;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'chefvision_app') THEN
        GRANT EXECUTE ON FUNCTION auth_verify_password_reset(text) TO chefvision_app;
    END IF;
END;
$$;

COMMIT;
