-- Remove legacy inventory tables after 008 migrates their rows into the
-- canonical product schema. Clean installs are unaffected.
DO $$
BEGIN
    DROP TABLE IF EXISTS inventory_stock_count_lines;
    DROP TABLE IF EXISTS inventory_stock_counts;
    DROP TABLE IF EXISTS inventory_stock_transactions;
    DROP TABLE IF EXISTS inventory_items;
END
$$;
