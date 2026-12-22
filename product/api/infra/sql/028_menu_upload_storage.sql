-- Store menu documents in object storage.
--
-- New uploads keep only the object key in Postgres. Legacy rows may still hold
-- inline bytes in file, so file becomes nullable while storage_key is set for
-- every new upload.

BEGIN;

ALTER TABLE menu_uploads
    ADD COLUMN IF NOT EXISTS storage_key TEXT;

ALTER TABLE menu_uploads
    ALTER COLUMN file DROP NOT NULL;

ALTER TABLE menu_uploads
    DROP CONSTRAINT IF EXISTS menu_uploads_content_present;

ALTER TABLE menu_uploads
    ADD CONSTRAINT menu_uploads_content_present
    CHECK (storage_key IS NOT NULL OR file IS NOT NULL);

COMMIT;
