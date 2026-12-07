-- Seed data for ChefVision product
-- Populates all core tables with realistic restaurant data.

BEGIN;

-- Restaurants
TRUNCATE restaurants, items, suppliers, item_stock, item_costs, recipes, recipe_items,
  customer_receipts, customer_receipt_items, item_transactions, invoices, invoice_items,
  purchase_orders, purchase_order_items, supplier_contracts, supplier_contract_items,
  inventory_counts, inventory_count_lines, uploaded_documents,
  accounting_categories, accounting_exports, bill_payments,
  labor_import_batches CASCADE;

INSERT INTO restaurants (id, name) OVERRIDING SYSTEM VALUE VALUES
  (1, 'Downtown'),
  (2, 'Harbor'),
  (3, 'Airport');

-- Items (stock/inventory)
INSERT INTO items (name, category, base_unit, description) VALUES
  ('Chicken Breast', 'Protein', 'lb', 'Fresh boneless skinless chicken breast'),
  ('Red Snapper Fillet', 'Seafood', 'lb', 'Fresh red snapper fillet'),
  ('Roma Tomato', 'Produce', 'lb', 'Fresh roma tomatoes'),
  ('Heavy Cream', 'Dairy', 'qt', 'Heavy whipping cream 36%'),
  ('Espresso Beans', 'Dry Goods', 'kg', 'Dark roast espresso beans'),
  ('Olive Oil', 'Dry Goods', 'L', 'Extra virgin olive oil'),
  ('Arborio Rice', 'Dry Goods', 'kg', 'Arborio rice for risotto'),
  ('Parmesan Cheese', 'Dairy', 'kg', 'Parmigiano-Reggiano'),
  ('Butter', 'Dairy', 'kg', 'Unsalted butter'),
  ('Garlic', 'Produce', 'kg', 'Fresh garlic'),
  ('Onion', 'Produce', 'kg', 'Yellow onions'),
  ('Salmon Fillet', 'Seafood', 'lb', 'Atlantic salmon fillet'),
  ('Prime Striploin', 'Protein', 'lb', 'Prime beef striploin'),
  ('Pork Shoulder', 'Protein', 'lb', 'Pork shoulder butt'),
  ('Beef Brisket', 'Protein', 'lb', 'Beef brisket'),
  ('Baby Gem Lettuce', 'Produce', 'case', 'Baby gem lettuce'),
  ('Delicata Squash', 'Produce', 'lb', 'Delicata squash'),
  ('Heirloom Tomato', 'Produce', 'lb', 'Heirloom tomatoes'),
  ('Burrata Cheese', 'Dairy', 'kg', 'Fresh burrata'),
  ('Tiramisu Base', 'Dessert', 'kg', 'Tiramisu base mix')
ON CONFLICT (name) DO NOTHING;

-- Stock levels for restaurant 1 (Downtown)
INSERT INTO item_stock (restaurant_id, item_id, quantity, par_quantity)
SELECT r.id, i.id,
  CASE i.name
    WHEN 'Chicken Breast' THEN 12 WHEN 'Red Snapper Fillet' THEN 8
    WHEN 'Roma Tomato' THEN 34 WHEN 'Heavy Cream' THEN 4
    WHEN 'Espresso Beans' THEN 6.5 WHEN 'Olive Oil' THEN 8
    WHEN 'Arborio Rice' THEN 15 WHEN 'Parmesan Cheese' THEN 5
    WHEN 'Butter' THEN 10 WHEN 'Garlic' THEN 3
    WHEN 'Onion' THEN 20 WHEN 'Salmon Fillet' THEN 14
    WHEN 'Prime Striploin' THEN 18 WHEN 'Pork Shoulder' THEN 25
    WHEN 'Beef Brisket' THEN 22 WHEN 'Baby Gem Lettuce' THEN 6
    WHEN 'Delicata Squash' THEN 40 WHEN 'Heirloom Tomato' THEN 12
    WHEN 'Burrata Cheese' THEN 4 WHEN 'Tiramisu Base' THEN 3
  END,
  CASE i.name
    WHEN 'Chicken Breast' THEN 40 WHEN 'Red Snapper Fillet' THEN 25
    WHEN 'Roma Tomato' THEN 50 WHEN 'Heavy Cream' THEN 12
    WHEN 'Espresso Beans' THEN 8 WHEN 'Olive Oil' THEN 10
    WHEN 'Arborio Rice' THEN 15 WHEN 'Parmesan Cheese' THEN 8
    WHEN 'Butter' THEN 12 WHEN 'Garlic' THEN 5
    WHEN 'Onion' THEN 25 WHEN 'Salmon Fillet' THEN 20
    WHEN 'Prime Striploin' THEN 25 WHEN 'Pork Shoulder' THEN 30
    WHEN 'Beef Brisket' THEN 25 WHEN 'Baby Gem Lettuce' THEN 10
    WHEN 'Delicata Squash' THEN 50 WHEN 'Heirloom Tomato' THEN 20
    WHEN 'Burrata Cheese' THEN 6 WHEN 'Tiramisu Base' THEN 5
  END
FROM items i
CROSS JOIN (SELECT id FROM restaurants WHERE name = 'Downtown') r
ON CONFLICT (restaurant_id, item_id) DO NOTHING;

-- Suppliers
INSERT INTO suppliers (name, email, phone) VALUES
  ('Premium Meats Co.', 'orders@premiummeats.com', '+1-555-0101'),
  ('Farm Fresh Produce', 'ap@farmfreshproduce.com', '+1-555-0102'),
  ('Coastal Seafood', 'sales@coastalseafood.com', '+1-555-0103')
ON CONFLICT DO NOTHING;

-- Item costs (latest unit cost per item per restaurant)
INSERT INTO item_costs (restaurant_id, item_id, unit_cost)
SELECT r.id, i.id,
  CASE name
    WHEN 'Chicken Breast' THEN 6.20 WHEN 'Red Snapper Fillet' THEN 13.00
    WHEN 'Roma Tomato' THEN 1.20 WHEN 'Heavy Cream' THEN 3.95
    WHEN 'Espresso Beans' THEN 14.80 WHEN 'Olive Oil' THEN 12.50
    WHEN 'Arborio Rice' THEN 4.80 WHEN 'Parmesan Cheese' THEN 18.40
    WHEN 'Butter' THEN 8.20 WHEN 'Garlic' THEN 5.60
    WHEN 'Onion' THEN 1.40 WHEN 'Salmon Fillet' THEN 16.40
    WHEN 'Prime Striploin' THEN 24.80 WHEN 'Pork Shoulder' THEN 5.20
    WHEN 'Beef Brisket' THEN 8.55 WHEN 'Baby Gem Lettuce' THEN 8.80
    WHEN 'Delicata Squash' THEN 2.40 WHEN 'Heirloom Tomato' THEN 4.20
    WHEN 'Burrata Cheese' THEN 15.60 WHEN 'Tiramisu Base' THEN 12.00
  END
FROM items i
CROSS JOIN (SELECT id FROM restaurants WHERE name = 'Downtown') r
WHERE NOT EXISTS (
  SELECT 1 FROM item_costs ic WHERE ic.restaurant_id = r.id AND ic.item_id = i.id
);

-- Recipes (menu items)
INSERT INTO recipes (restaurant_id, name, category, price)
SELECT r.id, v.name, v.category, v.price
FROM (VALUES
  ('Grilled Chicken Breast', 'Mains', 28.00),
  ('Pan Seared Red Snapper', 'Mains', 34.00),
  ('Risotto', 'Mains', 24.00),
  ('Caprese Salad', 'Starters', 14.00),
  ('Tiramisu', 'Desserts', 10.00),
  ('Espresso', 'Beverages', 4.50),
  ('Striploin Steak', 'Mains', 42.00),
  ('Pulled Pork Sandwich', 'Mains', 18.00),
  ('Brisket Plate', 'Mains', 32.00),
  ('Heirloom Tomato Salad', 'Starters', 12.00),
  ('Salmon Fillet', 'Mains', 36.00),
  ('Burrata Appetizer', 'Starters', 15.00)
) AS v(name, category, price)
CROSS JOIN (SELECT id FROM restaurants WHERE name = 'Downtown') r
ON CONFLICT (restaurant_id, name) DO NOTHING;

-- Recipe items (ingredient breakdown)
INSERT INTO recipe_items (recipe_id, item_id, quantity)
SELECT r.id, i.id, v.quantity
FROM (VALUES
  ('Grilled Chicken Breast', 'Chicken Breast', 0.5),
  ('Grilled Chicken Breast', 'Olive Oil', 0.02),
  ('Grilled Chicken Breast', 'Garlic', 0.01),
  ('Pan Seared Red Snapper', 'Red Snapper Fillet', 0.4),
  ('Pan Seared Red Snapper', 'Butter', 0.02),
  ('Pan Seared Red Snapper', 'Garlic', 0.005),
  ('Risotto', 'Arborio Rice', 0.15),
  ('Risotto', 'Parmesan Cheese', 0.03),
  ('Risotto', 'Butter', 0.02),
  ('Risotto', 'Onion', 0.05),
  ('Caprese Salad', 'Heirloom Tomato', 0.3),
  ('Caprese Salad', 'Burrata Cheese', 0.125),
  ('Caprese Salad', 'Olive Oil', 0.015),
  ('Tiramisu', 'Tiramisu Base', 0.2),
  ('Tiramisu', 'Heavy Cream', 0.1),
  ('Espresso', 'Espresso Beans', 0.02),
  ('Striploin Steak', 'Prime Striploin', 0.7),
  ('Striploin Steak', 'Butter', 0.03),
  ('Pulled Pork Sandwich', 'Pork Shoulder', 0.35),
  ('Brisket Plate', 'Beef Brisket', 0.5),
  ('Heirloom Tomato Salad', 'Heirloom Tomato', 0.25),
  ('Heirloom Tomato Salad', 'Olive Oil', 0.01),
  ('Salmon Fillet', 'Salmon Fillet', 0.5),
  ('Salmon Fillet', 'Butter', 0.02),
  ('Burrata Appetizer', 'Burrata Cheese', 0.15),
  ('Burrata Appetizer', 'Heirloom Tomato', 0.2)
) AS v(recipe_name, item_name, quantity)
JOIN recipes r ON r.name = v.recipe_name
JOIN items i ON i.name = v.item_name
ON CONFLICT (recipe_id, item_id) DO NOTHING;

-- Customer receipts (last 7 days of sales)
INSERT INTO customer_receipts (restaurant_id, receipt_number, business_date, channel, closed_at)
SELECT r.id,
  'R' || TO_CHAR(d::date, 'YYYYMMDD') || '-' || LPAD(n::text, 3, '0'),
  d::date,
  'in_person',
  d + INTERVAL '14 hour' + (n * INTERVAL '3 minute')
FROM generate_series(CURRENT_DATE - 6, CURRENT_DATE, '1 day') d
CROSS JOIN generate_series(1, 12) n
CROSS JOIN (SELECT id FROM restaurants WHERE name = 'Downtown') r
ON CONFLICT (restaurant_id, receipt_number) DO NOTHING;

-- Customer receipt items (what was sold)
INSERT INTO customer_receipt_items (customer_receipt_id, recipe_id, quantity, gross_price, net_price)
SELECT cr.id, r.id,
  1 + (cr.id + r.id) % 3,
  r.price,
  r.price * (1 + (cr.id + r.id) % 3)
FROM customer_receipts cr
CROSS JOIN LATERAL (
  SELECT id, price FROM recipes WHERE restaurant_id = cr.restaurant_id
  ORDER BY (id * cr.id) % 12 LIMIT 3
) r
ON CONFLICT (customer_receipt_id, recipe_id) DO NOTHING;

-- Item transactions: sale_usage generated from receipt items
INSERT INTO item_transactions (restaurant_id, item_id, transaction_type, quantity_delta, reason, customer_receipt_item_id, menu_item_id, occurred_at)
SELECT cr.restaurant_id, ri2.item_id, 'sale_usage',
  -(cri.quantity * ri2.quantity),
  'POS import',
  cri.id,
  cri.recipe_id,
  COALESCE(cr.closed_at, NOW())
FROM customer_receipt_items cri
JOIN customer_receipts cr ON cr.id = cri.customer_receipt_id
JOIN recipe_items ri2 ON ri2.recipe_id = cri.recipe_id
WHERE NOT EXISTS (
  SELECT 1 FROM item_transactions it
  WHERE it.customer_receipt_item_id = cri.id AND it.item_id = ri2.item_id
);

-- Invoices
INSERT INTO invoices (restaurant_id, supplier_id, invoice_number, status, invoice_date, due_date, subtotal, tax, total)
SELECT r.id, s.id, v.invoice_number, v.status, v.invoice_date::date, v.due_date::date, v.subtotal, v.tax, v.total
FROM (VALUES
  ('Premium Meats Co.', 'INV-2041', 'Paid', '2026-11-01', '2026-11-30', 1180.00, 81.40, 1284.40),
  ('Farm Fresh Produce', 'INV-2042', 'received', '2026-11-02', '2026-11-16', 705.00, 41.10, 762.10),
  ('Coastal Seafood', 'INV-2043', 'approved', '2026-11-04', '2026-12-04', 1710.00, 119.90, 1864.90)
) AS v(supplier_name, invoice_number, status, invoice_date, due_date, subtotal, tax, total)
JOIN suppliers s ON s.name = v.supplier_name
CROSS JOIN (SELECT id FROM restaurants WHERE name = 'Downtown') r
ON CONFLICT (restaurant_id, supplier_id, invoice_number) DO NOTHING;

-- Invoice items
INSERT INTO invoice_items (invoice_id, item_id, quantity, unit_cost, line_total)
SELECT inv.id, i.id, v.quantity, v.unit_cost, v.quantity * v.unit_cost
FROM (VALUES
  ('INV-2041', 'Prime Striploin', 18, 24.80),
  ('INV-2041', 'Pork Shoulder', 40, 5.20),
  ('INV-2041', 'Beef Brisket', 25, 8.55),
  ('INV-2042', 'Heirloom Tomato', 35, 4.20),
  ('INV-2042', 'Baby Gem Lettuce', 24, 8.80),
  ('INV-2042', 'Delicata Squash', 90, 2.40),
  ('INV-2043', 'Salmon Fillet', 30, 16.40),
  ('INV-2043', 'Red Snapper Fillet', 20, 13.00)
) AS v(invoice_number, item_name, quantity, unit_cost)
JOIN invoices inv ON inv.invoice_number = v.invoice_number
JOIN items i ON i.name = v.item_name
ON CONFLICT (invoice_id, item_id, unit_cost) DO NOTHING;

-- Purchase orders
INSERT INTO purchase_orders (restaurant_id, supplier_id, order_number, status, order_date, expected_date)
SELECT r.id, s.id, v.order_number, v.status, v.order_date::date, v.expected_date::date
FROM (VALUES
  ('Premium Meats Co.', 'PO-1041', 'sent', '2026-11-01', '2026-11-05'),
  ('Farm Fresh Produce', 'PO-1042', 'received', '2026-11-02', '2026-11-06'),
  ('Coastal Seafood', 'PO-1043', 'draft', '2026-11-04', '2026-11-08')
) AS v(supplier_name, order_number, status, order_date, expected_date)
JOIN suppliers s ON s.name = v.supplier_name
CROSS JOIN (SELECT id FROM restaurants WHERE name = 'Downtown') r
ON CONFLICT (order_number) DO NOTHING;

-- Purchase order items
INSERT INTO purchase_order_items (purchase_order_id, item_id, quantity_ordered, ordered_unit_cost)
SELECT po.id, i.id, v.quantity, v.unit_cost
FROM (VALUES
  ('PO-1041', 'Prime Striploin', 20, 24.80),
  ('PO-1041', 'Pork Shoulder', 40, 5.20),
  ('PO-1042', 'Heirloom Tomato', 35, 4.20),
  ('PO-1042', 'Baby Gem Lettuce', 24, 8.80),
  ('PO-1043', 'Salmon Fillet', 30, 16.40)
) AS v(order_number, item_name, quantity, unit_cost)
JOIN purchase_orders po ON po.order_number = v.order_number
JOIN items i ON i.name = v.item_name
ON CONFLICT (purchase_order_id, item_id) DO NOTHING;

-- Historical item costs for price history (2 previous periods)
INSERT INTO item_costs (restaurant_id, item_id, unit_cost, effective_at)
SELECT r.id, ic.item_id, ic.unit_cost * 0.95, NOW() - INTERVAL '60 days'
FROM item_costs ic
CROSS JOIN (SELECT id FROM restaurants WHERE name = 'Downtown') r
WHERE ic.restaurant_id = r.id AND ic.effective_at > NOW() - INTERVAL '30 days';

INSERT INTO item_costs (restaurant_id, item_id, unit_cost, effective_at)
SELECT r.id, ic.item_id, ic.unit_cost * 0.97, NOW() - INTERVAL '30 days'
FROM item_costs ic
CROSS JOIN (SELECT id FROM restaurants WHERE name = 'Downtown') r
WHERE ic.restaurant_id = r.id AND ic.effective_at > NOW() - INTERVAL '1 day';

COMMIT;
