-- This migration only applies to databases created before the legacy
-- inventory model was removed by 010.
DO $$
BEGIN
    IF to_regclass('public.inventory_items') IS NULL THEN
        RETURN;
    END IF;

    ALTER TABLE inventory_items
        ADD COLUMN IF NOT EXISTS restaurant_id BIGINT;

UPDATE inventory_items
SET restaurant_id = COALESCE(
    restaurant_id,
    (SELECT MIN(id) FROM restaurants)
)
WHERE restaurant_id IS NULL;

ALTER TABLE inventory_items
    ALTER COLUMN restaurant_id SET DEFAULT 1;

ALTER TABLE inventory_items
    ALTER COLUMN restaurant_id SET NOT NULL;

ALTER TABLE inventory_items
    ADD COLUMN IF NOT EXISTS desired_level NUMERIC(12, 2) NOT NULL DEFAULT 0;

ALTER TABLE inventory_items
    ADD COLUMN IF NOT EXISTS opening_quantity NUMERIC(12, 2) NOT NULL DEFAULT 0;

ALTER TABLE inventory_items
    ADD COLUMN IF NOT EXISTS yield_factor NUMERIC(6, 3) NOT NULL DEFAULT 1;

ALTER TABLE inventory_items
    ADD COLUMN IF NOT EXISTS active BOOLEAN NOT NULL DEFAULT true;

ALTER TABLE inventory_items
    DROP CONSTRAINT IF EXISTS inventory_items_restaurant_fk;

ALTER TABLE inventory_items
    ADD CONSTRAINT inventory_items_restaurant_fk
    FOREIGN KEY (restaurant_id) REFERENCES restaurants(id);

CREATE INDEX IF NOT EXISTS idx_inventory_items_restaurant
    ON inventory_items(restaurant_id);
END
$$;
