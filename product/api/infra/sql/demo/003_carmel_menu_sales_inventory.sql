-- Carmel demo data — Part 3: Menu, sales, and inventory movement
-- Recipes, POS receipts, sale usage, purchases, waste, and stock counts.

BEGIN;

INSERT INTO recipes (restaurant_id, name, category, price, active, created_at, updated_at)
SELECT r.id,
       seed.name,
       seed.category,
       seed.price,
       true,
       NOW(),
       NOW()
FROM (VALUES
    ('Margherita', 'Pizza', 17.00),
    ('Pepperoni Classica', 'Pizza', 19.00),
    ('Quattro Formaggi', 'Pizza', 22.00),
    ('Prosciutto e Funghi', 'Pizza', 23.00),
    ('Vegetariana', 'Pizza', 20.00),
    ('Spaghetti Pomodoro', 'Pasta', 16.00),
    ('Penne Arrabbiata', 'Pasta', 18.00),
    ('Fettuccine Alfredo', 'Pasta', 21.00),
    ('Rigatoni al Forno', 'Pasta', 23.00)
) AS seed(name, category, price)
JOIN restaurants r ON r.name = 'Carmel'
WHERE NOT EXISTS (
    SELECT 1 FROM recipes existing
    WHERE existing.restaurant_id = r.id AND existing.name = seed.name
);

INSERT INTO recipe_items (recipe_id, item_id, quantity, created_at, updated_at)
SELECT recipe.id,
       item.id,
       seed.quantity,
       NOW(),
       NOW()
FROM (VALUES
    ('Margherita', '00 Pizza Flour', 0.35),
    ('Margherita', 'Crushed Tomatoes', 0.18),
    ('Margherita', 'Mozzarella', 0.16),
    ('Margherita', 'Fresh Mozzarella', 0.05),
    ('Margherita', 'Fresh Basil', 0.01),
    ('Margherita', 'Extra Virgin Olive Oil', 0.02),
    ('Pepperoni Classica', '00 Pizza Flour', 0.35),
    ('Pepperoni Classica', 'Crushed Tomatoes', 0.18),
    ('Pepperoni Classica', 'Mozzarella', 0.18),
    ('Pepperoni Classica', 'Pepperoni', 0.06),
    ('Pepperoni Classica', 'Extra Virgin Olive Oil', 0.02),
    ('Quattro Formaggi', '00 Pizza Flour', 0.35),
    ('Quattro Formaggi', 'Crushed Tomatoes', 0.15),
    ('Quattro Formaggi', 'Mozzarella', 0.15),
    ('Quattro Formaggi', 'Fresh Mozzarella', 0.05),
    ('Quattro Formaggi', 'Ricotta', 0.06),
    ('Quattro Formaggi', 'Parmesan', 0.04),
    ('Quattro Formaggi', 'Pecorino Romano', 0.02),
    ('Prosciutto e Funghi', '00 Pizza Flour', 0.35),
    ('Prosciutto e Funghi', 'Crushed Tomatoes', 0.18),
    ('Prosciutto e Funghi', 'Mozzarella', 0.16),
    ('Prosciutto e Funghi', 'Mushrooms', 0.06),
    ('Prosciutto e Funghi', 'Prosciutto', 0.04),
    ('Prosciutto e Funghi', 'Extra Virgin Olive Oil', 0.02),
    ('Vegetariana', '00 Pizza Flour', 0.35),
    ('Vegetariana', 'Crushed Tomatoes', 0.18),
    ('Vegetariana', 'Mozzarella', 0.17),
    ('Vegetariana', 'Bell Peppers', 0.05),
    ('Vegetariana', 'Red Onions', 0.04),
    ('Vegetariana', 'Mushrooms', 0.05),
    ('Vegetariana', 'Black Olives', 0.03),
    ('Spaghetti Pomodoro', 'Spaghetti', 0.12),
    ('Spaghetti Pomodoro', 'Crushed Tomatoes', 0.15),
    ('Spaghetti Pomodoro', 'Garlic', 0.01),
    ('Spaghetti Pomodoro', 'Extra Virgin Olive Oil', 0.02),
    ('Spaghetti Pomodoro', 'Fresh Basil', 0.005),
    ('Spaghetti Pomodoro', 'Parmesan', 0.02),
    ('Penne Arrabbiata', 'Penne', 0.12),
    ('Penne Arrabbiata', 'Crushed Tomatoes', 0.15),
    ('Penne Arrabbiata', 'Garlic', 0.01),
    ('Penne Arrabbiata', 'Red Onions', 0.02),
    ('Penne Arrabbiata', 'Extra Virgin Olive Oil', 0.02),
    ('Penne Arrabbiata', 'Pecorino Romano', 0.02),
    ('Fettuccine Alfredo', 'Fettuccine', 0.12),
    ('Fettuccine Alfredo', 'Heavy Cream', 0.18),
    ('Fettuccine Alfredo', 'Butter', 0.03),
    ('Fettuccine Alfredo', 'Parmesan', 0.04),
    ('Fettuccine Alfredo', 'Garlic', 0.005),
    ('Rigatoni al Forno', 'Rigatoni', 0.12),
    ('Rigatoni al Forno', 'Crushed Tomatoes', 0.18),
    ('Rigatoni al Forno', 'Mozzarella', 0.08),
    ('Rigatoni al Forno', 'Ricotta', 0.04),
    ('Rigatoni al Forno', 'Parmesan', 0.02),
    ('Rigatoni al Forno', 'Panko Breadcrumbs', 0.01)
) AS seed(recipe_name, item_name, quantity)
JOIN restaurants r ON r.name = 'Carmel'
JOIN recipes recipe ON recipe.restaurant_id = r.id AND recipe.name = seed.recipe_name
JOIN items item ON item.name = seed.item_name
ON CONFLICT (recipe_id, item_id) DO NOTHING;

WITH RECURSIVE date_series AS (
    SELECT (CURRENT_DATE - 9)::date AS business_date, 1 AS day_seq
    UNION ALL
    SELECT (business_date + 1)::date, day_seq + 1
    FROM date_series
    WHERE business_date < CURRENT_DATE - 1
), menu_rank AS (
    SELECT recipe.id,
           recipe.name,
           recipe.price,
           ROW_NUMBER() OVER (ORDER BY recipe.name) AS menu_seq
    FROM recipes recipe
    JOIN restaurants r ON r.id = recipe.restaurant_id
    WHERE r.name = 'Carmel'
), receipt_dates AS (
    SELECT date_series.business_date,
           date_series.day_seq,
           receipt_seq
    FROM date_series
    CROSS JOIN generate_series(1, 6) AS receipt_seq
)
INSERT INTO customer_receipts (
    restaurant_id, receipt_number, business_date, closed_at
)
SELECT r.id,
       'R-' || TO_CHAR(rd.business_date, 'YYYYMMDD') || '-' || LPAD(rd.receipt_seq::text, 3, '0'),
       rd.business_date,
       rd.business_date::timestamp
         + CASE WHEN rd.receipt_seq <= 2 THEN INTERVAL '13 hour' ELSE INTERVAL '19 hour' END
         + (rd.receipt_seq * INTERVAL '7 minute')
FROM receipt_dates rd
JOIN restaurants r ON r.name = 'Carmel'
WHERE NOT EXISTS (
    SELECT 1 FROM customer_receipts existing
    WHERE existing.restaurant_id = r.id
      AND existing.receipt_number = 'R-' || TO_CHAR(rd.business_date, 'YYYYMMDD') || '-' || LPAD(rd.receipt_seq::text, 3, '0')
);

WITH RECURSIVE date_series AS (
    SELECT (CURRENT_DATE - 9)::date AS business_date, 1 AS day_seq
    UNION ALL
    SELECT (business_date + 1)::date, day_seq + 1
    FROM date_series
    WHERE business_date < CURRENT_DATE - 1
), receipt_dates AS (
    SELECT date_series.business_date, date_series.day_seq, receipt_seq
    FROM date_series
    CROSS JOIN generate_series(1, 6) AS receipt_seq
), menu_rank AS (
    SELECT recipe.id,
           recipe.price,
           ROW_NUMBER() OVER (ORDER BY recipe.name) AS ranked_menu_seq
    FROM recipes recipe
    JOIN restaurants r ON r.id = recipe.restaurant_id
    WHERE r.name = 'Carmel'
), selected_menu AS (
    SELECT rd.business_date,
           rd.day_seq,
           rd.receipt_seq,
           menu.id,
           menu.price,
           ((rd.day_seq * 6 + rd.receipt_seq) % 9) + 1 AS match_seq,
           menu.ranked_menu_seq
    FROM receipt_dates rd
    CROSS JOIN menu_rank menu
), matched_menu AS (
    SELECT business_date, day_seq, receipt_seq, id, price
    FROM selected_menu
    WHERE match_seq = ranked_menu_seq
)
INSERT INTO customer_receipt_items (
    customer_receipt_id, recipe_id, quantity, gross_price, discount, net_price, created_at
)
SELECT receipt.id,
       matched.id,
       1 + ((matched.day_seq * 3 + matched.receipt_seq * 2 + matched.id) % 3),
       ROUND(matched.price * (1 + ((matched.day_seq * 3 + matched.receipt_seq * 2 + matched.id) % 3)), 2),
       0,
       ROUND(matched.price * (1 + ((matched.day_seq * 3 + matched.receipt_seq * 2 + matched.id) % 3)), 2),
       NOW()
FROM matched_menu matched
JOIN restaurants r ON r.name = 'Carmel'
JOIN customer_receipts receipt
  ON receipt.restaurant_id = r.id
 AND receipt.business_date = matched.business_date
 AND receipt.receipt_number = 'R-' || TO_CHAR(matched.business_date, 'YYYYMMDD') || '-' || LPAD(matched.receipt_seq::text, 3, '0')
WHERE NOT EXISTS (
    SELECT 1 FROM customer_receipt_items existing
    WHERE existing.customer_receipt_id = receipt.id AND existing.recipe_id = matched.id
);

INSERT INTO item_transactions (
    restaurant_id, item_id, transaction_type, quantity_delta, reason,
    invoice_item_id, unit_cost, reference, occurred_at
)
SELECT inv.restaurant_id,
       ii.item_id,
       'purchase',
       ii.quantity,
       'Supplier invoice ' || inv.invoice_number,
       ii.id,
       ii.unit_cost,
       inv.invoice_number,
       inv.invoice_date::timestamp + INTERVAL '12:00'
FROM invoices inv
JOIN invoice_items ii ON ii.invoice_id = inv.id
WHERE inv.restaurant_id = (SELECT id FROM restaurants WHERE name = 'Carmel')
  AND NOT EXISTS (
      SELECT 1
      FROM item_transactions existing
      WHERE existing.invoice_item_id = ii.id
        AND existing.transaction_type = 'purchase'
  );

INSERT INTO item_transactions (
    restaurant_id, item_id, transaction_type, quantity_delta, reason,
    customer_receipt_item_id, menu_item_id, unit_cost, reference, occurred_at
)
SELECT receipt.restaurant_id,
       recipe_item.item_id,
       'sale_usage',
       -(recipe_item.quantity * receipt_item.quantity),
       'POS sale — ' || recipe.name,
       receipt_item.id,
       recipe.id,
       COALESCE(cost.unit_cost, 0),
       receipt.receipt_number,
       receipt.closed_at
FROM customer_receipt_items receipt_item
JOIN customer_receipts receipt ON receipt.id = receipt_item.customer_receipt_id
JOIN recipes recipe ON recipe.id = receipt_item.recipe_id
JOIN recipe_items recipe_item ON recipe_item.recipe_id = recipe.id
LEFT JOIN LATERAL (
    SELECT cost.unit_cost
    FROM item_costs cost
    WHERE cost.item_id = recipe_item.item_id
    ORDER BY cost.effective_at DESC
    LIMIT 1
) cost ON true
WHERE receipt.restaurant_id = (SELECT id FROM restaurants WHERE name = 'Carmel')
  AND NOT EXISTS (
      SELECT 1
      FROM item_transactions existing
      WHERE existing.customer_receipt_item_id = receipt_item.id
        AND existing.item_id = recipe_item.item_id
        AND existing.transaction_type = 'sale_usage'
  );

INSERT INTO item_transactions (
    restaurant_id, item_id, transaction_type, quantity_delta, reason,
    unit_cost, reference, occurred_at
)
SELECT r.id,
       item.id,
       'waste',
       -seed.quantity,
       seed.reason,
       COALESCE(cost.unit_cost, 0),
       seed.reference,
       seed.occurred_date::timestamp
FROM (VALUES
    ('Fresh Basil', 0.40, 'Spoilage', 'WASTE-BASIL-1205', CURRENT_DATE - 2),
    ('Mushrooms', 0.80, 'Trim and spoilage', 'WASTE-MUSH-1205', CURRENT_DATE - 2),
    ('Heavy Cream', 1.50, 'Expired', 'WASTE-CREAM-1206', CURRENT_DATE - 1),
    ('00 Pizza Flour', 1.20, 'Damaged bag', 'WASTE-FLOUR-1206', CURRENT_DATE - 1)
) AS seed(item_name, quantity, reason, reference, occurred_date)
JOIN restaurants r ON r.name = 'Carmel'
JOIN items item ON item.name = seed.item_name
LEFT JOIN LATERAL (
    SELECT cost.unit_cost
    FROM item_costs cost
    WHERE cost.item_id = item.id
    ORDER BY cost.effective_at DESC
    LIMIT 1
) cost ON true
WHERE NOT EXISTS (
    SELECT 1
    FROM item_transactions existing
    WHERE existing.restaurant_id = r.id
      AND existing.item_id = item.id
      AND existing.transaction_type = 'waste'
      AND existing.reference = seed.reference
);

INSERT INTO inventory_counts (
    restaurant_id, count_number, status, sheet_name, created_by,
    counted_at, notes
)
SELECT r.id,
       seed.count_number,
       seed.status,
       seed.sheet_name,
       seed.created_by,
       seed.counted_at,
       seed.notes
FROM (VALUES
    ('CNT-CARMEL-1118', 'submitted', 'Mid-November full count', 'Elena Rossi', (CURRENT_DATE - 19)::timestamp + INTERVAL '21:30', 'Monthly full count before inventory review.'),
    ('CNT-CARMEL-1204', 'submitted', 'Weekly cold-storage count', 'Marco Bianchi', (CURRENT_DATE - 3)::timestamp + INTERVAL '21:30', 'Weekly count of cheese, dairy, produce, and proteins.'),
    ('CNT-CARMEL-1207-DRAFT', 'draft', 'Dry-goods spot count', 'Elena Rossi', NULL, 'Draft count prepared for tonight.')
) AS seed(count_number, status, sheet_name, created_by, counted_at, notes)
JOIN restaurants r ON r.name = 'Carmel'
ON CONFLICT (count_number) DO NOTHING;

INSERT INTO inventory_count_lines (
    inventory_count_id, item_id, system_quantity, counted_quantity
)
SELECT count.id,
       item.id,
       stock.quantity,
       stock.quantity
FROM (VALUES
    ('CNT-CARMEL-1204',
        ARRAY['Mozzarella', 'Fresh Mozzarella', 'Parmesan', 'Ricotta', 'Pecorino Romano', 'Heavy Cream', 'Butter', 'Eggs', 'Roma Tomatoes', 'Garlic', 'Fresh Basil', 'Mushrooms', 'Pepperoni', 'Italian Sausage'])
) AS seed(count_number, item_names)
JOIN restaurants r ON r.name = 'Carmel'
JOIN inventory_counts count
  ON count.restaurant_id = r.id
 AND count.count_number = seed.count_number
JOIN items item ON item.name = ANY(seed.item_names)
JOIN item_stock stock
  ON stock.restaurant_id = r.id
 AND stock.item_id = item.id
WHERE NOT EXISTS (
    SELECT 1 FROM inventory_count_lines existing
    WHERE existing.inventory_count_id = count.id AND existing.item_id = item.id
);

INSERT INTO inventory_count_lines (
    inventory_count_id, item_id, system_quantity, counted_quantity
)
SELECT count.id,
       item.id,
       stock.quantity + 2,
       stock.quantity + CASE
           WHEN item.name = '00 Pizza Flour' THEN 0
           WHEN item.name = 'Extra Virgin Olive Oil' THEN -1
           WHEN item.name = 'Spaghetti' THEN 0
           WHEN item.name = 'Penne' THEN 1
           WHEN item.name = 'Panko Breadcrumbs' THEN 0
           WHEN item.name = 'Crushed Tomatoes' THEN -2
           WHEN item.name = 'Active Dry Yeast' THEN 0
           ELSE 0
       END
FROM (VALUES
    ('CNT-CARMEL-1118',
        ARRAY['00 Pizza Flour', 'Extra Virgin Olive Oil', 'Spaghetti', 'Penne', 'Panko Breadcrumbs', 'Crushed Tomatoes', 'Active Dry Yeast'])
) AS seed(count_number, item_names)
JOIN restaurants r ON r.name = 'Carmel'
JOIN inventory_counts count
  ON count.restaurant_id = r.id
 AND count.count_number = seed.count_number
JOIN items item ON item.name = ANY(seed.item_names)
JOIN item_stock stock
  ON stock.restaurant_id = r.id
 AND stock.item_id = item.id
WHERE NOT EXISTS (
    SELECT 1 FROM inventory_count_lines existing
    WHERE existing.inventory_count_id = count.id AND existing.item_id = item.id
);

INSERT INTO inventory_count_lines (
    inventory_count_id, item_id, system_quantity, counted_quantity
)
SELECT count.id,
       item.id,
       stock.quantity,
       NULL
FROM (VALUES
    ('CNT-CARMEL-1207-DRAFT',
        ARRAY['00 Pizza Flour', 'Semolina Flour', 'All-Purpose Flour', 'Active Dry Yeast', 'Fine Sea Salt', 'Granulated Sugar', 'Spaghetti', 'Penne'])
) AS seed(count_number, item_names)
JOIN restaurants r ON r.name = 'Carmel'
JOIN inventory_counts count
  ON count.restaurant_id = r.id
 AND count.count_number = seed.count_number
JOIN items item ON item.name = ANY(seed.item_names)
JOIN item_stock stock
  ON stock.restaurant_id = r.id
 AND stock.item_id = item.id
WHERE NOT EXISTS (
    SELECT 1 FROM inventory_count_lines existing
    WHERE existing.inventory_count_id = count.id AND existing.item_id = item.id
);

INSERT INTO item_transactions (
    restaurant_id, item_id, transaction_type, quantity_delta, reason,
    inventory_count_id, unit_cost, reference, occurred_at
)
SELECT count.restaurant_id,
       line.item_id,
       'count_adjustment',
       line.counted_quantity - line.system_quantity,
       'Stock count variance',
       count.id,
       COALESCE(cost.unit_cost, 0),
       count.count_number,
       count.counted_at
FROM inventory_counts count
JOIN inventory_count_lines line ON line.inventory_count_id = count.id
LEFT JOIN LATERAL (
    SELECT cost.unit_cost
    FROM item_costs cost
    WHERE cost.item_id = line.item_id
    ORDER BY cost.effective_at DESC
    LIMIT 1
) cost ON true
WHERE count.restaurant_id = (SELECT id FROM restaurants WHERE name = 'Carmel')
  AND count.count_number = 'CNT-CARMEL-1118'
  AND line.counted_quantity - line.system_quantity <> 0
  AND NOT EXISTS (
      SELECT 1
      FROM item_transactions existing
      WHERE existing.inventory_count_id = count.id
        AND existing.item_id = line.item_id
        AND existing.transaction_type = 'count_adjustment'
  );

UPDATE inventory_count_lines line
SET item_transaction_id = adjustment.id
FROM item_transactions adjustment
JOIN inventory_counts count
  ON count.id = adjustment.inventory_count_id
WHERE line.inventory_count_id = count.id
  AND line.item_id = adjustment.item_id
  AND adjustment.transaction_type = 'count_adjustment';

COMMIT;
