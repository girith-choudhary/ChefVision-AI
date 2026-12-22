-- Menu photos and files uploaded to build the restaurant's menu.
--
-- Menus arrive as one or more photos or PDFs. The original bytes are kept so
-- the menu can be re-processed, and the extracted menu payload is stored in
-- extraction for the uploaded files that produced it.

BEGIN;

CREATE TABLE IF NOT EXISTS menu_uploads (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    restaurant_id BIGINT NOT NULL REFERENCES restaurants(id) ON DELETE CASCADE,
    filename TEXT NOT NULL,
    content_type VARCHAR(120) NOT NULL,
    size_bytes BIGINT NOT NULL CHECK (size_bytes >= 0),
    file BYTEA NOT NULL,
    extraction JSONB NOT NULL DEFAULT '{}'::jsonb,
    uploaded_by BIGINT REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_menu_uploads_restaurant
    ON menu_uploads (restaurant_id, created_at DESC);

ALTER TABLE menu_uploads ENABLE ROW LEVEL SECURITY;
ALTER TABLE menu_uploads FORCE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS tenant_isolation ON menu_uploads;
CREATE POLICY tenant_isolation ON menu_uploads
    USING (restaurant_id = app_current_restaurant_id() OR app_rls_bypassed())
    WITH CHECK (restaurant_id = app_current_restaurant_id() OR app_rls_bypassed());

COMMIT;
