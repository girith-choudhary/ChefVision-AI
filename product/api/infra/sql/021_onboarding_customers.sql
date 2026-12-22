-- Onboarding customer identity and completion state.
--
-- A user account can exist before it is assigned to a restaurant. New
-- signups start in 'onboarding' and become 'active' when the platform
-- creates their restaurant and assigns their membership.
--
-- Apply after 020_checklist_attachments.sql.

BEGIN;

SELECT set_config('app.bypass_rls', 'on', true);

ALTER TABLE users
    ADD COLUMN IF NOT EXISTS onboarding_status VARCHAR(24) NOT NULL
        DEFAULT 'onboarding'
        CHECK (onboarding_status IN ('onboarding', 'active'));

UPDATE users u
SET onboarding_status = 'active'
WHERE u.onboarding_status = 'onboarding'
  AND EXISTS (
      SELECT 1
      FROM restaurant_memberships rm
      WHERE rm.user_id = u.id
        AND rm.active = true
  );

UPDATE users
SET email = lower(btrim(email))
WHERE email IS NOT NULL
  AND email <> lower(btrim(email));

UPDATE users u
SET email = lower(btrim(u.external_id))
WHERE (u.email IS NULL OR btrim(u.email) = '')
  AND u.external_id ~* '^[^@\s]+@[^@\s]+\.[^@\s]+$'
  AND NOT EXISTS (
      SELECT 1
      FROM users other
      WHERE other.id <> u.id
        AND lower(btrim(other.email)) = lower(btrim(u.external_id))
  );

CREATE UNIQUE INDEX IF NOT EXISTS idx_users_email_lower
    ON users (lower(email))
    WHERE email IS NOT NULL AND btrim(email) <> '';

CREATE INDEX IF NOT EXISTS idx_users_onboarding_status
    ON users (onboarding_status, created_at);

COMMIT;
