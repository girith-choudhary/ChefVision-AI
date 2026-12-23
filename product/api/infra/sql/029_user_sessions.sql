-- Single active session token per user and an append-only auth event log.
--
-- Replaces revoked_tokens: logout clears users.current_token, and a bearer
-- token is accepted only while the sha256 of its `jti` claim matches
-- users.current_token. user_sessions appends one row per login, logout and
-- password-reset request (plus the login issued after a reset), so the
-- single-session check can later be widened to multiple sessions by reading
-- the session history instead of users.current_token.
--
-- Apply after 028_menu_upload_storage.sql.

BEGIN;

DROP TABLE IF EXISTS revoked_tokens;

ALTER TABLE users
    ADD COLUMN IF NOT EXISTS current_token TEXT;

CREATE TABLE IF NOT EXISTS user_sessions (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    event VARCHAR(32) NOT NULL
        CHECK (event IN ('login', 'logout', 'password_reset')),
    token_hash TEXT NOT NULL,
    expires_at TIMESTAMPTZ,
    parent_id BIGINT REFERENCES user_sessions(id),
    request_ip INET,
    request_id VARCHAR(64),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_user_sessions_user_created
    ON user_sessions (user_id, created_at DESC, id DESC);
CREATE INDEX IF NOT EXISTS idx_user_sessions_token_hash
    ON user_sessions (token_hash);
CREATE INDEX IF NOT EXISTS idx_user_sessions_expires_at
    ON user_sessions (expires_at);

ALTER TABLE user_sessions ENABLE ROW LEVEL SECURITY;
ALTER TABLE user_sessions FORCE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS tenant_isolation ON user_sessions;
CREATE POLICY tenant_isolation ON user_sessions
    USING (user_id = app_current_user_id() OR app_rls_bypassed())
    WITH CHECK (user_id = app_current_user_id() OR app_rls_bypassed());

CREATE OR REPLACE FUNCTION user_sessions_append_only()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF current_user = 'chefvision_app' THEN
        RAISE EXCEPTION 'user_sessions is append-only';
    END IF;
    IF TG_OP = 'DELETE' THEN
        RETURN OLD;
    END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS user_sessions_append_only ON user_sessions;
CREATE TRIGGER user_sessions_append_only
BEFORE UPDATE OR DELETE ON user_sessions
FOR EACH ROW EXECUTE FUNCTION user_sessions_append_only();

CREATE OR REPLACE FUNCTION auth_create_password_reset(
    p_email text,
    p_code_hash text,
    p_expires_at timestamptz,
    p_request_ip inet DEFAULT NULL,
    p_request_id text DEFAULT NULL
)
RETURNS TABLE (user_id BIGINT, email VARCHAR(254), display_name VARCHAR(180))
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_user users%ROWTYPE;
BEGIN
    SELECT u.* INTO v_user
    FROM users u
    WHERE lower(u.email) = lower(p_email)
      AND u.active = true
    ORDER BY u.id
    LIMIT 1;

    IF v_user.id IS NULL THEN
        RETURN;
    END IF;

    INSERT INTO user_sessions
        (user_id, event, token_hash, expires_at, request_ip, request_id)
    VALUES
        (v_user.id, 'password_reset', p_code_hash, p_expires_at, p_request_ip, p_request_id);

    RETURN QUERY SELECT v_user.id, v_user.email, v_user.display_name;
END;
$$;

CREATE OR REPLACE FUNCTION auth_consume_password_reset(
    p_code_hash text,
    p_new_password_hash text,
    p_session_token_hash text,
    p_session_expires_at timestamptz,
    p_request_ip inet DEFAULT NULL,
    p_request_id text DEFAULT NULL
)
RETURNS TABLE (user_id BIGINT, email VARCHAR(254), display_name VARCHAR(180))
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_reset user_sessions%ROWTYPE;
    v_user users%ROWTYPE;
BEGIN
    PERFORM pg_advisory_xact_lock(hashtextextended(p_code_hash, 0));

    SELECT s.* INTO v_reset
    FROM user_sessions s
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
    ORDER BY s.id DESC
    LIMIT 1
    FOR UPDATE;

    IF v_reset.id IS NULL THEN
        RETURN;
    END IF;

    SELECT u.* INTO v_user
    FROM users u
    WHERE u.id = v_reset.user_id
      AND u.active = true;

    IF v_user.id IS NULL THEN
        RETURN;
    END IF;

    UPDATE users
       SET password_hash = p_new_password_hash,
           current_token = p_session_token_hash,
           updated_at = CURRENT_TIMESTAMP
     WHERE id = v_user.id;

    INSERT INTO user_sessions
        (user_id, event, token_hash, expires_at, parent_id, request_ip, request_id)
    VALUES
        (v_user.id, 'login', p_session_token_hash, p_session_expires_at, v_reset.id,
         p_request_ip, p_request_id);

    RETURN QUERY SELECT v_user.id, v_user.email, v_user.display_name;
END;
$$;

REVOKE ALL ON FUNCTION auth_create_password_reset(text, text, timestamptz, inet, text) FROM PUBLIC;
REVOKE ALL ON FUNCTION auth_consume_password_reset(text, text, text, timestamptz, inet, text) FROM PUBLIC;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'chefvision_app') THEN
        GRANT EXECUTE ON FUNCTION auth_create_password_reset(text, text, timestamptz, inet, text) TO chefvision_app;
        GRANT EXECUTE ON FUNCTION auth_consume_password_reset(text, text, text, timestamptz, inet, text) TO chefvision_app;
        REVOKE UPDATE, DELETE ON user_sessions FROM chefvision_app;
    END IF;
END;
$$;

COMMIT;
