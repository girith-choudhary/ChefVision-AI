-- Checklist attachments: photo and voice evidence stored for the tenant.
--
-- Apply after 019_checklists.sql. Attachment URLs are relative to this API
-- (/checklists/attachments/{id}) and are what photo/voice step responses store.

BEGIN;

CREATE TABLE IF NOT EXISTS checklist_attachments (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    restaurant_id BIGINT NOT NULL REFERENCES restaurants(id) ON DELETE CASCADE,
    content_type VARCHAR(120) NOT NULL,
    size_bytes INTEGER NOT NULL CHECK (size_bytes >= 0),
    file BYTEA NOT NULL,
    uploaded_by BIGINT REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_checklist_attachments_restaurant
    ON checklist_attachments (restaurant_id);

ALTER TABLE checklist_attachments ENABLE ROW LEVEL SECURITY;
ALTER TABLE checklist_attachments FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_isolation ON checklist_attachments;
CREATE POLICY tenant_isolation ON checklist_attachments
    USING (restaurant_id = app_current_restaurant_id() OR app_rls_bypassed())
    WITH CHECK (restaurant_id = app_current_restaurant_id() OR app_rls_bypassed());

DROP TRIGGER IF EXISTS audit_changes ON checklist_attachments;
CREATE TRIGGER audit_changes AFTER INSERT OR UPDATE OR DELETE ON checklist_attachments
    FOR EACH ROW EXECUTE FUNCTION audit_record_change();

COMMIT;
