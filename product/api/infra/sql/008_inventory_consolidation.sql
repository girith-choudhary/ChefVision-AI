-- Consolidate the parallel inventory model into the canonical product schema.
-- Clean installs created by 001 have no parallel tables, so this is a no-op.
DO $$
BEGIN
    IF to_regclass('public.inventory_items') IS NULL THEN
        RETURN;
    END IF;

    ALTER TABLE item_stock
        ADD COLUMN IF NOT EXISTS par_unit VARCHAR(24) NOT NULL DEFAULT '',
        ADD COLUMN IF NOT EXISTS location VARCHAR(60) NOT NULL DEFAULT 'Main kitchen',
        ADD COLUMN IF NOT EXISTS conversion VARCHAR(60) NOT NULL DEFAULT '',
        ADD COLUMN IF NOT EXISTS desired_level NUMERIC(18, 4) NOT NULL DEFAULT 0,
        ADD COLUMN IF NOT EXISTS opening_quantity NUMERIC(18, 4) NOT NULL DEFAULT 0,
        ADD COLUMN IF NOT EXISTS yield_factor NUMERIC(8, 4) NOT NULL DEFAULT 1;

    ALTER TABLE item_costs
        ADD COLUMN IF NOT EXISTS source VARCHAR(80) NOT NULL DEFAULT '';

    ALTER TABLE item_transactions
        ADD COLUMN IF NOT EXISTS unit_cost NUMERIC(18, 4) NOT NULL DEFAULT 0,
        ADD COLUMN IF NOT EXISTS reference VARCHAR(120) NOT NULL DEFAULT '';

    ALTER TABLE inventory_counts
        ADD COLUMN IF NOT EXISTS sheet_name VARCHAR(120) NOT NULL DEFAULT '',
        ADD COLUMN IF NOT EXISTS created_by VARCHAR(120) NOT NULL DEFAULT '';

    ALTER TABLE inventory_count_lines
        ALTER COLUMN counted_quantity DROP NOT NULL;

    INSERT INTO items (name, category, base_unit, description, active, created_at, updated_at)
    SELECT name, category, unit, '', active, updated_at, updated_at
    FROM inventory_items
    WHERE NOT EXISTS (SELECT 1 FROM items old_item WHERE old_item.name = inventory_items.name)
    ON CONFLICT (name) DO UPDATE
    SET updated_at = EXCLUDED.updated_at;

    INSERT INTO item_stock (
        restaurant_id, item_id, quantity, par_quantity, par_unit, location, conversion,
        desired_level, opening_quantity, yield_factor, created_at, updated_at
    )
    SELECT old_item.restaurant_id,
           old_item.item_id,
           old_item.quantity,
           old_item.par_level,
           old_item.par_unit,
           old_item.location,
           old_item.conversion,
           old_item.desired_level,
           old_item.opening_quantity,
           old_item.yield_factor,
           old_item.updated_at,
           old_item.updated_at
    FROM (
        SELECT i.id AS item_id, s.*
        FROM inventory_items s
        JOIN items i ON i.name = s.name
    ) old_item
    WHERE NOT EXISTS (
        SELECT 1 FROM item_stock stock
        WHERE stock.restaurant_id = old_item.restaurant_id
          AND stock.item_id = old_item.item_id
    );

    INSERT INTO item_costs (restaurant_id, item_id, unit_cost, source, effective_at, created_at)
    SELECT stock.restaurant_id,
           stock.item_id,
           old_stock.unit_cost,
           old_stock.cost_source,
           old_stock.updated_at,
           old_stock.updated_at
    FROM inventory_items old_stock
    JOIN item_stock stock ON stock.restaurant_id = old_stock.restaurant_id
    JOIN items item ON item.id = stock.item_id AND item.name = old_stock.name
    WHERE old_stock.unit_cost > 0
      AND NOT EXISTS (
          SELECT 1 FROM item_costs cost
          WHERE cost.restaurant_id = stock.restaurant_id
            AND cost.item_id = stock.item_id
            AND cost.unit_cost = old_stock.unit_cost
            AND cost.source = old_stock.cost_source
            AND cost.effective_at = old_stock.updated_at
      );

    INSERT INTO inventory_counts (
        restaurant_id, count_number, status, sheet_name, created_by,
        counted_at, notes, created_at, updated_at
    )
    SELECT restaurant_id,
           'MIGRATED-' || id,
           status,
           sheet_name,
           created_by,
           counted_at,
           notes,
           created_at,
           COALESCE(counted_at, created_at)
    FROM inventory_stock_counts
    WHERE NOT EXISTS (
        SELECT 1 FROM inventory_counts canonical
        WHERE canonical.count_number = 'MIGRATED-' || inventory_stock_counts.id
    );

    INSERT INTO inventory_count_lines (
        inventory_count_id, item_id, system_quantity, counted_quantity,
        item_transaction_id, created_at, updated_at
    )
    SELECT canonical.id,
           old_item.id,
           old_line.expected_quantity,
           old_line.counted_quantity,
           NULL,
           COALESCE(canonical.counted_at, canonical.created_at),
           COALESCE(canonical.counted_at, canonical.created_at)
    FROM inventory_stock_count_lines old_line
    JOIN inventory_counts canonical
      ON canonical.count_number = 'MIGRATED-' || old_line.stock_count_id
    JOIN inventory_items old_stock ON old_stock.id = old_line.inventory_item_id
    JOIN items old_item ON old_item.name = old_stock.name
    WHERE NOT EXISTS (
        SELECT 1 FROM inventory_count_lines canonical_line
        WHERE canonical_line.inventory_count_id = canonical.id
          AND canonical_line.item_id = old_item.id
          AND canonical_line.system_quantity = old_line.expected_quantity
          AND COALESCE(canonical_line.counted_quantity, 0) = COALESCE(old_line.counted_quantity, 0)
    );

    INSERT INTO item_transactions (
        restaurant_id, item_id, transaction_type, quantity_delta, reason,
        unit_cost, reference, occurred_at, created_at
    )
    SELECT stock.restaurant_id,
           item.id,
           old_transaction.transaction_type::text::item_transaction_type,
           old_transaction.quantity_delta,
           old_transaction.reason,
           old_transaction.unit_cost,
           old_transaction.reference,
           old_transaction.occurred_at,
           old_transaction.occurred_at
    FROM inventory_stock_transactions old_transaction
    JOIN inventory_items old_stock ON old_stock.id = old_transaction.inventory_item_id
    JOIN item_stock stock ON stock.restaurant_id = old_stock.restaurant_id
    JOIN items item ON item.id = stock.item_id AND item.name = old_stock.name
    WHERE NOT EXISTS (
        SELECT 1 FROM item_transactions canonical
        WHERE canonical.item_id = item.id
          AND canonical.transaction_type = old_transaction.transaction_type::text::item_transaction_type
          AND canonical.quantity_delta = old_transaction.quantity_delta
          AND canonical.occurred_at = old_transaction.occurred_at
          AND COALESCE(canonical.reference, '') = old_transaction.reference
    );
END
$$;
