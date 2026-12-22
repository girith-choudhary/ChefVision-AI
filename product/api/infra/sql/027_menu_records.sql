-- Menu records and their uploaded source documents.
--
-- An upload creates a menu record first, linked to the stored document URLs.
-- Processing then fills parsed_data and structured_data and links the recipes
-- created from that menu back to the menu record.

BEGIN;

CREATE TABLE IF NOT EXISTS menus (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    restaurant_id BIGINT NOT NULL REFERENCES restaurants(id) ON DELETE CASCADE,
    status VARCHAR(24) NOT NULL DEFAULT 'processing',
    document_urls JSONB NOT NULL DEFAULT '[]'::jsonb,
    parsed_data JSONB NOT NULL DEFAULT '{}'::jsonb,
    structured_data JSONB NOT NULL DEFAULT '{}'::jsonb,
    error_message TEXT,
    uploaded_by BIGINT REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    processed_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_menus_restaurant
    ON menus (restaurant_id, created_at DESC);

ALTER TABLE menus ENABLE ROW LEVEL SECURITY;
ALTER TABLE menus FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_isolation ON menus;
CREATE POLICY tenant_isolation ON menus
    USING (restaurant_id = app_current_restaurant_id() OR app_rls_bypassed())
    WITH CHECK (restaurant_id = app_current_restaurant_id() OR app_rls_bypassed());

CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS menus_set_updated_at ON menus;
CREATE TRIGGER menus_set_updated_at BEFORE UPDATE ON menus
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

ALTER TABLE menu_uploads
    ADD COLUMN IF NOT EXISTS menu_id BIGINT REFERENCES menus(id) ON DELETE CASCADE;

CREATE INDEX IF NOT EXISTS idx_menu_uploads_menu
    ON menu_uploads (menu_id);

ALTER TABLE recipes
    ADD COLUMN IF NOT EXISTS menu_id BIGINT REFERENCES menus(id) ON DELETE SET NULL;
ALTER TABLE recipes
    ADD COLUMN IF NOT EXISTS description TEXT;

CREATE INDEX IF NOT EXISTS idx_recipes_menu
    ON recipes (menu_id);

COMMIT;
