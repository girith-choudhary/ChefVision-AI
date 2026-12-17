-- Password credentials for first-party username/password login.
-- Apply after 015_audit_record_id_text.sql.

BEGIN;

ALTER TABLE users
    ADD COLUMN IF NOT EXISTS password_hash TEXT;

COMMIT;
