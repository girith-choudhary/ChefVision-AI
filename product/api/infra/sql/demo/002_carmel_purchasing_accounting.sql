-- Carmel demo data — Part 2: Purchasing and accounting
-- Purchase orders, supplier invoices, item costs, accounting categories,
-- uploaded source documents, exports, and payments.

BEGIN;

INSERT INTO accounting_categories (restaurant_id, name, item_category, notes)
SELECT r.id,
       seed.account_name,
       seed.item_category,
       seed.notes
FROM (VALUES
    ('Food - Dry Goods', 'Dry Goods', 'Flour, yeast, pasta, and shelf-stable supplies.'),
    ('Food - Oils', 'Oils', 'Cooking and finishing oils.'),
    ('Food - Pasta', 'Pasta', 'Dried pasta inventory.'),
    ('Food - Cheese', 'Cheese', 'Mozzarella, Parmesan, and specialty cheeses.'),
    ('Food - Dairy', 'Dairy', 'Cream, butter, and eggs.'),
    ('Food - Produce', 'Produce', 'Tomatoes, aromatics, herbs, and vegetables.'),
    ('Food - Meat', 'Meat', 'Cured and prepared proteins.')
) AS seed(account_name, item_category, notes)
JOIN restaurants r ON r.name = 'Carmel'
WHERE NOT EXISTS (
    SELECT 1
    FROM accounting_categories existing
    WHERE existing.restaurant_id = r.id
      AND existing.name = seed.account_name
);

INSERT INTO purchase_orders (
    restaurant_id, supplier_id, supplier_contract_id, order_number, status,
    order_date, expected_date, notes
)
SELECT r.id,
       s.id,
       sc.id,
       seed.order_number,
       seed.status,
       seed.order_date,
       seed.expected_date,
       seed.notes
FROM (VALUES
    ('PO-GG-2611', 'Golden Gate Dry Goods', 'received', DATE '2026-11-20', DATE '2026-11-25', 'Monthly dry goods, pasta, and oil replenishment.'),
    ('PO-BC-2611', 'Bellagio Cheese Company', 'received', DATE '2026-11-20', DATE '2026-11-23', 'Cheese and dairy replenishment.'),
    ('PO-SV-2612', 'Sunset Valley Produce', 'submitted', DATE '2026-12-01', DATE '2026-12-05', 'Weekly produce order; partial delivery received.'),
    ('PO-BCP-2612', 'Bay City Proteins', 'submitted', DATE '2026-12-04', DATE '2026-12-08', 'Protein order awaiting delivery.')
) AS seed(order_number, supplier_name, status, order_date, expected_date, notes)
JOIN restaurants r ON r.name = 'Carmel'
JOIN suppliers s ON s.name = seed.supplier_name
JOIN supplier_contracts sc
  ON sc.supplier_id = s.id
 AND sc.restaurant_id = r.id
ON CONFLICT (order_number) DO NOTHING;

INSERT INTO purchase_order_items (
    purchase_order_id, item_id, quantity_ordered, quantity_invoiced,
    ordered_unit_cost, currency
)
SELECT po.id,
       i.id,
       seed.quantity_ordered,
       0,
       seed.unit_cost,
       'USD'
FROM (VALUES
    ('PO-GG-2611', '00 Pizza Flour', 100.0, 1.18),
    ('PO-GG-2611', 'Semolina Flour', 25.0, 1.35),
    ('PO-GG-2611', 'All-Purpose Flour', 25.0, 0.92),
    ('PO-GG-2611', 'Active Dry Yeast', 5.0, 12.40),
    ('PO-GG-2611', 'Fine Sea Salt', 20.0, 1.10),
    ('PO-GG-2611', 'Granulated Sugar', 15.0, 1.05),
    ('PO-GG-2611', 'Extra Virgin Olive Oil', 12.0, 13.20),
    ('PO-GG-2611', 'Spaghetti', 10.0, 2.35),
    ('PO-GG-2611', 'Penne', 10.0, 2.20),
    ('PO-GG-2611', 'Fettuccine', 5.0, 2.60),
    ('PO-GG-2611', 'Rigatoni', 5.0, 2.45),
    ('PO-GG-2611', 'Panko Breadcrumbs', 5.0, 3.15),
    ('PO-BC-2611', 'Mozzarella', 20.0, 8.90),
    ('PO-BC-2611', 'Fresh Mozzarella', 8.0, 11.80),
    ('PO-BC-2611', 'Parmesan', 5.0, 18.50),
    ('PO-BC-2611', 'Ricotta', 5.0, 7.40),
    ('PO-BC-2611', 'Pecorino Romano', 3.0, 21.20),
    ('PO-BC-2611', 'Heavy Cream', 8.0, 5.60),
    ('PO-BC-2611', 'Butter', 5.0, 9.80),
    ('PO-BC-2611', 'Eggs', 120.0, 0.32),
    ('PO-SV-2612', 'Crushed Tomatoes', 30.0, 2.70),
    ('PO-SV-2612', 'Tomato Paste', 6.0, 3.10),
    ('PO-SV-2612', 'Roma Tomatoes', 15.0, 3.40),
    ('PO-SV-2612', 'Garlic', 5.0, 7.80),
    ('PO-SV-2612', 'Yellow Onions', 20.0, 1.35),
    ('PO-SV-2612', 'Red Onions', 8.0, 1.60),
    ('PO-SV-2612', 'Fresh Basil', 2.0, 16.00),
    ('PO-SV-2612', 'Mushrooms', 10.0, 6.20),
    ('PO-SV-2612', 'Bell Peppers', 8.0, 4.30),
    ('PO-SV-2612', 'Black Olives', 5.0, 5.10),
    ('PO-SV-2612', 'Spinach', 4.0, 7.20),
    ('PO-SV-2612', 'Arugula', 2.0, 11.40),
    ('PO-BCP-2612', 'Pepperoni', 10.0, 12.80),
    ('PO-BCP-2612', 'Italian Sausage', 12.0, 10.40),
    ('PO-BCP-2612', 'Grilled Chicken', 8.0, 13.90),
    ('PO-BCP-2612', 'Prosciutto', 2.0, 28.50),
    ('PO-BCP-2612', 'Anchovies', 100.0, 0.55)
) AS seed(order_number, item_name, quantity_ordered, unit_cost)
JOIN restaurants r ON r.name = 'Carmel'
JOIN suppliers s ON s.name = (
    CASE
        WHEN seed.order_number LIKE 'PO-GG-%' THEN 'Golden Gate Dry Goods'
        WHEN seed.order_number LIKE 'PO-BC-2611%' THEN 'Bellagio Cheese Company'
        WHEN seed.order_number LIKE 'PO-SV-%' THEN 'Sunset Valley Produce'
        WHEN seed.order_number LIKE 'PO-BCP-%' THEN 'Bay City Proteins'
    END
)
JOIN purchase_orders po
  ON po.restaurant_id = r.id
 AND po.supplier_id = s.id
 AND po.order_number = seed.order_number
JOIN items i ON i.name = seed.item_name
WHERE NOT EXISTS (
    SELECT 1 FROM purchase_order_items existing
    WHERE existing.purchase_order_id = po.id AND existing.item_id = i.id
);

INSERT INTO invoices (
    restaurant_id, supplier_id, purchase_order_id, invoice_number, status,
    invoice_date, due_date, notes, subtotal, tax, total, currency
)
SELECT r.id,
       s.id,
       po.id,
       seed.invoice_number,
       'posted',
       seed.invoice_date,
       seed.invoice_date + INTERVAL '30 days',
       seed.notes,
       0,
       0,
       0,
       'USD'
FROM (VALUES
    ('GG-INV-2655', 'Golden Gate Dry Goods', NULL::varchar, DATE '2026-10-25', 'Earlier dry-goods price snapshot.'),
    ('BC-INV-9108', 'Bellagio Cheese Company', NULL::varchar, DATE '2026-10-27', 'Earlier cheese and dairy price snapshot.'),
    ('GG-INV-2781', 'Golden Gate Dry Goods', 'PO-GG-2611', DATE '2026-11-25', 'Monthly dry goods, pasta, and oil invoice.'),
    ('BC-INV-9317', 'Bellagio Cheese Company', 'PO-BC-2611', DATE '2026-11-23', 'Cheese and dairy invoice.'),
    ('SV-INV-4401', 'Sunset Valley Produce', 'PO-SV-2612', DATE '2026-12-03', 'Partial weekly produce delivery.')
) AS seed(invoice_number, supplier_name, order_number, invoice_date, notes)
JOIN restaurants r ON r.name = 'Carmel'
JOIN suppliers s ON s.name = seed.supplier_name
LEFT JOIN purchase_orders po
  ON po.restaurant_id = r.id
 AND po.supplier_id = s.id
 AND po.order_number = seed.order_number
WHERE NOT EXISTS (
    SELECT 1 FROM invoices existing
    WHERE existing.restaurant_id = r.id
      AND existing.supplier_id = s.id
      AND existing.invoice_number = seed.invoice_number
);

INSERT INTO invoice_items (
    invoice_id, item_id, purchase_order_item_id, quantity, unit, unit_cost, line_total, currency
)
SELECT inv.id,
       i.id,
       poi.id,
       seed.quantity,
       i.base_unit,
       seed.unit_cost,
       ROUND(seed.quantity * seed.unit_cost, 2),
       'USD'
FROM (VALUES
    ('GG-INV-2655', '00 Pizza Flour', 50.0, 1.08),
    ('GG-INV-2655', 'Semolina Flour', 15.0, 1.25),
    ('GG-INV-2655', 'Extra Virgin Olive Oil', 6.0, 12.40),
    ('GG-INV-2655', 'Spaghetti', 5.0, 2.20),
    ('BC-INV-9108', 'Mozzarella', 15.0, 8.35),
    ('BC-INV-9108', 'Parmesan', 4.0, 17.25),
    ('BC-INV-9108', 'Butter', 3.0, 9.20),
    ('BC-INV-9108', 'Heavy Cream', 5.0, 5.10),
    ('GG-INV-2781', '00 Pizza Flour', 100.0, 1.18),
    ('GG-INV-2781', 'Semolina Flour', 25.0, 1.35),
    ('GG-INV-2781', 'All-Purpose Flour', 25.0, 0.92),
    ('GG-INV-2781', 'Active Dry Yeast', 5.0, 12.40),
    ('GG-INV-2781', 'Fine Sea Salt', 20.0, 1.10),
    ('GG-INV-2781', 'Granulated Sugar', 15.0, 1.05),
    ('GG-INV-2781', 'Extra Virgin Olive Oil', 12.0, 13.20),
    ('GG-INV-2781', 'Spaghetti', 10.0, 2.35),
    ('GG-INV-2781', 'Penne', 10.0, 2.20),
    ('GG-INV-2781', 'Fettuccine', 5.0, 2.60),
    ('GG-INV-2781', 'Rigatoni', 5.0, 2.45),
    ('GG-INV-2781', 'Panko Breadcrumbs', 5.0, 3.15),
    ('BC-INV-9317', 'Mozzarella', 20.0, 8.90),
    ('BC-INV-9317', 'Fresh Mozzarella', 8.0, 11.80),
    ('BC-INV-9317', 'Parmesan', 5.0, 18.50),
    ('BC-INV-9317', 'Ricotta', 5.0, 7.40),
    ('BC-INV-9317', 'Pecorino Romano', 3.0, 21.20),
    ('BC-INV-9317', 'Heavy Cream', 8.0, 5.60),
    ('BC-INV-9317', 'Butter', 5.0, 9.80),
    ('BC-INV-9317', 'Eggs', 120.0, 0.32),
    ('SV-INV-4401', 'Crushed Tomatoes', 25.0, 2.70),
    ('SV-INV-4401', 'Tomato Paste', 6.0, 3.10),
    ('SV-INV-4401', 'Roma Tomatoes', 12.0, 3.40),
    ('SV-INV-4401', 'Garlic', 4.0, 7.80),
    ('SV-INV-4401', 'Yellow Onions', 15.0, 1.35),
    ('SV-INV-4401', 'Red Onions', 6.0, 1.60),
    ('SV-INV-4401', 'Fresh Basil', 1.5, 16.00),
    ('SV-INV-4401', 'Mushrooms', 8.0, 6.20)
) AS seed(invoice_number, item_name, quantity, unit_cost)
JOIN restaurants r ON r.name = 'Carmel'
JOIN suppliers s ON s.name = (
    CASE
        WHEN seed.invoice_number LIKE 'GG-%' THEN 'Golden Gate Dry Goods'
        WHEN seed.invoice_number LIKE 'BC-%' THEN 'Bellagio Cheese Company'
        WHEN seed.invoice_number LIKE 'SV-%' THEN 'Sunset Valley Produce'
    END
)
JOIN invoices inv
  ON inv.restaurant_id = r.id
 AND inv.supplier_id = s.id
 AND inv.invoice_number = seed.invoice_number
JOIN items i ON i.name = seed.item_name
LEFT JOIN purchase_order_items poi
  ON poi.purchase_order_id = inv.purchase_order_id
 AND poi.item_id = i.id
WHERE NOT EXISTS (
    SELECT 1 FROM invoice_items existing
    WHERE existing.invoice_id = inv.id
      AND existing.item_id = i.id
      AND existing.unit_cost = seed.unit_cost
);

UPDATE invoices inv
SET subtotal = line_totals.subtotal,
    tax = ROUND(line_totals.subtotal * 0.0825, 2),
    total = line_totals.subtotal + ROUND(line_totals.subtotal * 0.0825, 2)
FROM (
    SELECT invoice_id, SUM(line_total) AS subtotal
    FROM invoice_items
    GROUP BY invoice_id
) line_totals
WHERE inv.id = line_totals.invoice_id;

UPDATE purchase_order_items poi
SET quantity_invoiced = invoiced.quantity
FROM (
    SELECT ii.purchase_order_item_id, SUM(ii.quantity) AS quantity
    FROM invoice_items ii
    WHERE ii.purchase_order_item_id IS NOT NULL
    GROUP BY ii.purchase_order_item_id
) invoiced
WHERE poi.id = invoiced.purchase_order_item_id;

UPDATE purchase_orders po
SET status = 'received'
WHERE po.restaurant_id = (SELECT id FROM restaurants WHERE name = 'Carmel')
  AND po.order_number IN ('PO-GG-2611', 'PO-BC-2611')
  AND NOT EXISTS (
      SELECT 1
      FROM purchase_order_items poi
      WHERE poi.purchase_order_id = po.id
        AND poi.quantity_invoiced < poi.quantity_ordered
  );

INSERT INTO item_costs (
    restaurant_id, item_id, supplier_id, invoice_item_id, unit_cost,
    source, currency, effective_at
)
SELECT sc.restaurant_id,
       sci.item_id,
       sc.supplier_id,
       NULL,
       sci.agreed_unit_cost,
       'contract',
       'USD',
       sc.start_date::timestamp + INTERVAL '09:00'
FROM supplier_contracts sc
JOIN supplier_contract_items sci ON sci.supplier_contract_id = sc.id
WHERE sc.restaurant_id = (SELECT id FROM restaurants WHERE name = 'Carmel')
  AND NOT EXISTS (
      SELECT 1
      FROM item_costs existing
      WHERE existing.restaurant_id = sc.restaurant_id
        AND existing.item_id = sci.item_id
        AND existing.supplier_id = sc.supplier_id
        AND existing.source = 'contract'
        AND existing.effective_at = sc.start_date::timestamp + INTERVAL '09:00'
  );

INSERT INTO item_costs (
    restaurant_id, item_id, supplier_id, invoice_item_id, unit_cost,
    source, currency, effective_at
)
SELECT inv.restaurant_id,
       ii.item_id,
       inv.supplier_id,
       ii.id,
       ii.unit_cost,
       inv.invoice_number,
       inv.currency,
       inv.invoice_date::timestamp + INTERVAL '12:00'
FROM invoices inv
JOIN invoice_items ii ON ii.invoice_id = inv.id
WHERE inv.restaurant_id = (SELECT id FROM restaurants WHERE name = 'Carmel')
ON CONFLICT (invoice_item_id) DO NOTHING;

INSERT INTO uploaded_documents (
    restaurant_id, source, source_channel, filename, content_type, size_bytes,
    classification, classification_confidence, classification_data,
    extraction_method, extraction_data, target_table, target_id
)
SELECT inv.restaurant_id,
       'accounting',
       'email',
       seed.filename,
       'application/pdf',
       seed.size_bytes,
       'invoice',
       0.9800,
       json_build_object('supplier', s.name, 'invoice_number', inv.invoice_number),
       'pdf_text',
       json_build_object('invoice_number', inv.invoice_number, 'invoice_date', inv.invoice_date),
       'invoices',
       inv.id
FROM (VALUES
    ('GG-INV-2655', 'GG-INV-2655.pdf', 148320),
    ('BC-INV-9108', 'BC-INV-9108.pdf', 132870),
    ('GG-INV-2781', 'GG-INV-2781.pdf', 205410),
    ('BC-INV-9317', 'BC-INV-9317.pdf', 189220),
    ('SV-INV-4401', 'SV-INV-4401.pdf', 164560)
) AS seed(invoice_number, filename, size_bytes)
JOIN restaurants r ON r.name = 'Carmel'
JOIN suppliers s ON s.name = (
    CASE
        WHEN seed.invoice_number LIKE 'GG-%' THEN 'Golden Gate Dry Goods'
        WHEN seed.invoice_number LIKE 'BC-%' THEN 'Bellagio Cheese Company'
        WHEN seed.invoice_number LIKE 'SV-%' THEN 'Sunset Valley Produce'
    END
)
JOIN invoices inv
  ON inv.restaurant_id = r.id
 AND inv.supplier_id = s.id
 AND inv.invoice_number = seed.invoice_number
WHERE NOT EXISTS (
    SELECT 1
    FROM uploaded_documents existing
    WHERE existing.target_table = 'invoices'
      AND existing.target_id = inv.id
      AND existing.filename = seed.filename
);

INSERT INTO uploaded_documents (
    restaurant_id, source, source_channel, filename, content_type, size_bytes,
    classification, classification_confidence, classification_data,
    extraction_method, extraction_data, target_table, target_id
)
SELECT r.id,
       'accounting',
       'vendor_portal',
       'PO-BCP-2612.pdf',
       'application/pdf',
       92340,
       'purchase_order',
       0.9900,
       json_build_object('supplier', s.name, 'order_number', po.order_number),
       'pdf_text',
       json_build_object('order_number', po.order_number, 'status', po.status),
       'purchase_orders',
       po.id
FROM restaurants r
JOIN suppliers s ON s.name = 'Bay City Proteins'
JOIN purchase_orders po
  ON po.restaurant_id = r.id
 AND po.supplier_id = s.id
WHERE po.order_number = 'PO-BCP-2612'
  AND NOT EXISTS (
      SELECT 1
      FROM uploaded_documents existing
      WHERE existing.target_table = 'purchase_orders'
        AND existing.target_id = po.id
        AND existing.filename = 'PO-BCP-2612.pdf'
  );

INSERT INTO bill_payments (
    restaurant_id, invoice_id, amount, currency, status, payment_method,
    reference, scheduled_for, paid_at
)
SELECT r.id,
       inv.id,
       CASE WHEN seed.payment_kind = 'full' THEN inv.total ELSE ROUND(inv.total * 0.50, 2) END,
       'USD',
       CASE WHEN seed.payment_kind = 'full' THEN 'paid' ELSE 'scheduled' END,
       seed.payment_method,
       seed.reference,
       seed.payment_timestamp,
       CASE WHEN seed.payment_kind = 'full' THEN seed.payment_timestamp ELSE NULL END
FROM (VALUES
    ('BC-INV-9317', 'full', 'ach', 'ACH-BC-9317', TIMESTAMP '2026-12-06 09:00'),
    ('GG-INV-2781', 'half', 'check', 'CHK-100482', TIMESTAMP '2026-12-18 09:00')
) AS seed(invoice_number, payment_kind, payment_method, reference, payment_timestamp)
JOIN restaurants r ON r.name = 'Carmel'
JOIN suppliers s ON s.name = (
    CASE
        WHEN seed.invoice_number LIKE 'GG-%' THEN 'Golden Gate Dry Goods'
        WHEN seed.invoice_number LIKE 'BC-%' THEN 'Bellagio Cheese Company'
    END
)
JOIN invoices inv
  ON inv.restaurant_id = r.id
 AND inv.supplier_id = s.id
 AND inv.invoice_number = seed.invoice_number
WHERE NOT EXISTS (
    SELECT 1
    FROM bill_payments existing
    WHERE existing.invoice_id = inv.id
      AND existing.reference = seed.reference
);

INSERT INTO accounting_exports (
    invoice_id, purchase_order_id, target, external_id, status,
    request_data, response_data
)
SELECT inv.id,
       NULL,
       'quickbooks',
       'QB-INV-' || inv.invoice_number,
       'exported',
       json_build_object('invoice_number', inv.invoice_number, 'total', inv.total),
       json_build_object('accepted', true, 'external_id', 'QB-INV-' || inv.invoice_number)
FROM restaurants r
JOIN suppliers s ON s.name = 'Bellagio Cheese Company'
JOIN invoices inv
  ON inv.restaurant_id = r.id
 AND inv.supplier_id = s.id
WHERE inv.invoice_number = 'BC-INV-9317'
  AND NOT EXISTS (
      SELECT 1
      FROM accounting_exports existing
      WHERE existing.invoice_id = inv.id
        AND existing.target = 'quickbooks'
  );

INSERT INTO accounting_exports (
    invoice_id, purchase_order_id, target, external_id, status,
    request_data, response_data
)
SELECT NULL,
       po.id,
       'vendor_portal',
       'VP-' || po.order_number,
       'exported',
       json_build_object('order_number', po.order_number, 'status', po.status),
       json_build_object('accepted', true, 'external_id', 'VP-' || po.order_number)
FROM restaurants r
JOIN suppliers s ON s.name = 'Sunset Valley Produce'
JOIN purchase_orders po
  ON po.restaurant_id = r.id
 AND po.supplier_id = s.id
WHERE po.order_number = 'PO-SV-2612'
  AND NOT EXISTS (
      SELECT 1
      FROM accounting_exports existing
      WHERE existing.purchase_order_id = po.id
        AND existing.target = 'vendor_portal'
  );

COMMIT;
