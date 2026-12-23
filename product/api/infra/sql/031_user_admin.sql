-- Platform-wide admin flag used by internal admin-only UI routes.
--
-- Apply after 030_password_reset_verify.sql.

BEGIN;

ALTER TABLE users
    ADD COLUMN IF NOT EXISTS is_admin BOOLEAN NOT NULL DEFAULT false;

COMMIT;
