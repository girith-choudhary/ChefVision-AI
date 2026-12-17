-- Carmel demo data — Part 1: Core master data
-- Restaurant, ingredients, stock, suppliers, contracts, and staff.

BEGIN;

INSERT INTO restaurants (name)
SELECT 'Carmel'
WHERE NOT EXISTS (SELECT 1 FROM restaurants WHERE name = 'Carmel');

INSERT INTO suppliers (restaurant_id, name, email, phone, active)
SELECT r.id, seed.name, seed.email, seed.phone, true
FROM (VALUES
    ('Golden Gate Dry Goods', 'orders@goldengatedry.example', '(415) 555-0110'),
    ('Bellagio Cheese Company', 'sales@bellagiocheese.example', '(415) 555-0120'),
    ('Sunset Valley Produce', 'fresh@sunsetvalley.example', '(831) 555-0130'),
    ('Bay City Proteins', 'orders@baycityproteins.example', '(415) 555-0140')
) AS seed(name, email, phone)
JOIN restaurants r ON r.name = 'Carmel'
WHERE NOT EXISTS (SELECT 1 FROM suppliers existing WHERE existing.name = seed.name);

INSERT INTO supplier_contracts (
    supplier_id, restaurant_id, name, start_date, payment_terms, status
)
SELECT supplier.id,
       r.id,
       seed.contract_name,
       DATE '2026-01-01',
       seed.payment_terms,
       'active'
FROM (VALUES
    ('Golden Gate Dry Goods', 'Golden Gate Dry Goods 2026 Agreement', 'Net 30'),
    ('Bellagio Cheese Company', 'Bellagio Cheese 2026 Agreement', 'Net 15'),
    ('Sunset Valley Produce', 'Sunset Valley Produce 2026 Agreement', 'Net 14'),
    ('Bay City Proteins', 'Bay City Proteins 2026 Agreement', 'Net 21')
) AS seed(supplier_name, contract_name, payment_terms)
JOIN suppliers supplier ON supplier.name = seed.supplier_name
JOIN restaurants r ON r.name = 'Carmel'
WHERE NOT EXISTS (
    SELECT 1
    FROM supplier_contracts existing
    WHERE existing.supplier_id = supplier.id
      AND existing.restaurant_id = r.id
      AND existing.name = seed.contract_name
);

INSERT INTO items (name, category, base_unit, description, active)
SELECT seed.name, seed.category, seed.base_unit, seed.description, true
FROM (VALUES
    ('00 Pizza Flour', 'Dry Goods', 'kg', 'Fine-milled flour for Neapolitan-style pizza dough.'),
    ('Semolina Flour', 'Dry Goods', 'kg', 'Coarse flour for dusting and fresh pasta.'),
    ('All-Purpose Flour', 'Dry Goods', 'kg', 'General kitchen flour.'),
    ('Active Dry Yeast', 'Dry Goods', 'kg', 'Pizza dough yeast.'),
    ('Fine Sea Salt', 'Dry Goods', 'kg', 'Dough, sauce, and finishing salt.'),
    ('Granulated Sugar', 'Dry Goods', 'kg', 'Balances tomato acidity.'),
    ('Extra Virgin Olive Oil', 'Oils', 'L', 'Finishing and cooking oil.'),
    ('Spaghetti', 'Pasta', 'kg', 'Classic spaghetti.'),
    ('Penne', 'Pasta', 'kg', 'Tube pasta for baked and sauced dishes.'),
    ('Fettuccine', 'Pasta', 'kg', 'Flat pasta for Alfredo.'),
    ('Rigatoni', 'Pasta', 'kg', 'Ridged pasta for hearty sauces.'),
    ('Panko Breadcrumbs', 'Dry Goods', 'kg', 'Crisp topping for baked pasta.'),
    ('Mozzarella', 'Cheese', 'kg', 'Low-moisture pizza mozzarella.'),
    ('Fresh Mozzarella', 'Cheese', 'kg', 'Soft mozzarella for Margherita pizza.'),
    ('Parmesan', 'Cheese', 'kg', 'Aged grating cheese.'),
    ('Ricotta', 'Cheese', 'kg', 'White pizza and baked pasta cheese.'),
    ('Pecorino Romano', 'Cheese', 'kg', 'Sharp Italian grating cheese.'),
    ('Heavy Cream', 'Dairy', 'L', 'Alfredo and cream sauces.'),
    ('Butter', 'Dairy', 'kg', 'Sauce and finishing butter.'),
    ('Eggs', 'Dairy', 'ea', 'Fresh pasta and kitchen prep.'),
    ('Crushed Tomatoes', 'Produce', 'kg', 'Pizza and pasta sauce base.'),
    ('Tomato Paste', 'Produce', 'kg', 'Concentrated tomato flavor.'),
    ('Roma Tomatoes', 'Produce', 'kg', 'Fresh topping tomatoes.'),
    ('Garlic', 'Produce', 'kg', 'Aromatics for sauces and toppings.'),
    ('Yellow Onions', 'Produce', 'kg', 'Sauce and prep aromatics.'),
    ('Red Onions', 'Produce', 'kg', 'Pizza topping onions.'),
    ('Fresh Basil', 'Produce', 'kg', 'Margherita and pasta garnish.'),
    ('Mushrooms', 'Produce', 'kg', 'Pizza and pasta topping.'),
    ('Bell Peppers', 'Produce', 'kg', 'Pizza topping.'),
    ('Black Olives', 'Produce', 'kg', 'Pizza topping.'),
    ('Spinach', 'Produce', 'kg', 'White pizza and pasta.'),
    ('Arugula', 'Produce', 'kg', 'Finished pizza garnish.'),
    ('Pepperoni', 'Meat', 'kg', 'Sliced pizza topping.'),
    ('Italian Sausage', 'Meat', 'kg', 'Crumbled pizza and pasta topping.'),
    ('Grilled Chicken', 'Meat', 'kg', 'Prepared pizza and pasta protein.'),
    ('Prosciutto', 'Meat', 'kg', 'Finished pizza and antipasti protein.'),
    ('Anchovies', 'Meat', 'ea', 'Salted pizza topping.')
) AS seed(name, category, base_unit, description)
WHERE NOT EXISTS (SELECT 1 FROM items existing WHERE existing.name = seed.name);

INSERT INTO item_stock (
    restaurant_id, item_id, quantity, par_quantity, par_unit, location,
    conversion, desired_level, opening_quantity, yield_factor
)
SELECT r.id,
       item.id,
       seed.quantity,
       seed.par_quantity,
       seed.par_unit,
       seed.location,
       seed.conversion,
       seed.desired_level,
       seed.opening_quantity,
       seed.yield_factor
FROM (VALUES
    ('00 Pizza Flour', 75.0, 100.0, 'kg', 'Dry storage', '1 bag = 25 kg', 100.0, 75.0, 1.000),
    ('Semolina Flour', 20.0, 30.0, 'kg', 'Dry storage', '1 bag = 25 kg', 30.0, 20.0, 1.000),
    ('All-Purpose Flour', 30.0, 40.0, 'kg', 'Dry storage', '1 bag = 25 kg', 40.0, 30.0, 1.000),
    ('Active Dry Yeast', 1.5, 2.5, 'kg', 'Dry storage', '1 case = 10 kg', 2.5, 1.5, 1.000),
    ('Fine Sea Salt', 12.0, 20.0, 'kg', 'Dry storage', '1 case = 20 kg', 20.0, 12.0, 1.000),
    ('Granulated Sugar', 8.0, 15.0, 'kg', 'Dry storage', '1 case = 20 kg', 15.0, 8.0, 1.000),
    ('Extra Virgin Olive Oil', 14.0, 24.0, 'L', 'Dry storage', '1 case = 12 L', 24.0, 14.0, 1.000),
    ('Spaghetti', 10.0, 16.0, 'kg', 'Dry storage', '1 case = 10 kg', 16.0, 10.0, 1.000),
    ('Penne', 9.0, 14.0, 'kg', 'Dry storage', '1 case = 10 kg', 14.0, 9.0, 1.000),
    ('Fettuccine', 6.0, 10.0, 'kg', 'Dry storage', '1 case = 10 kg', 10.0, 6.0, 1.000),
    ('Rigatoni', 5.0, 8.0, 'kg', 'Dry storage', '1 case = 10 kg', 8.0, 5.0, 1.000),
    ('Panko Breadcrumbs', 4.0, 6.0, 'kg', 'Dry storage', '1 case = 10 kg', 6.0, 4.0, 1.000),
    ('Mozzarella', 22.0, 35.0, 'kg', 'Walk-in cooler', '1 case = 10 kg', 35.0, 22.0, 1.000),
    ('Fresh Mozzarella', 8.0, 12.0, 'kg', 'Walk-in cooler', '1 case = 6 kg', 12.0, 8.0, 1.000),
    ('Parmesan', 6.0, 10.0, 'kg', 'Walk-in cooler', '1 case = 5 kg', 10.0, 6.0, 1.000),
    ('Ricotta', 4.0, 7.0, 'kg', 'Walk-in cooler', '1 case = 6 kg', 7.0, 4.0, 1.000),
    ('Pecorino Romano', 3.0, 5.0, 'kg', 'Walk-in cooler', '1 case = 5 kg', 5.0, 3.0, 1.000),
    ('Heavy Cream', 9.0, 15.0, 'L', 'Walk-in cooler', '1 case = 12 L', 15.0, 9.0, 1.000),
    ('Butter', 5.0, 8.0, 'kg', 'Walk-in cooler', '1 case = 10 kg', 8.0, 5.0, 1.000),
    ('Eggs', 90.0, 144.0, 'ea', 'Walk-in cooler', '1 case = 180 ea', 144.0, 90.0, 1.000),
    ('Crushed Tomatoes', 35.0, 50.0, 'kg', 'Dry storage', '1 case = 12 kg', 50.0, 35.0, 1.000),
    ('Tomato Paste', 7.0, 12.0, 'kg', 'Dry storage', '1 case = 12 kg', 12.0, 7.0, 1.000),
    ('Roma Tomatoes', 12.0, 18.0, 'kg', 'Walk-in cooler', '1 case = 10 kg', 18.0, 12.0, 0.950),
    ('Garlic', 3.5, 6.0, 'kg', 'Walk-in cooler', '1 case = 5 kg', 6.0, 3.5, 0.900),
    ('Yellow Onions', 14.0, 20.0, 'kg', 'Walk-in cooler', '1 case = 20 kg', 20.0, 14.0, 0.900),
    ('Red Onions', 6.0, 10.0, 'kg', 'Walk-in cooler', '1 case = 10 kg', 10.0, 6.0, 0.900),
    ('Fresh Basil', 1.2, 2.0, 'kg', 'Walk-in cooler', '1 case = 1 kg', 2.0, 1.2, 0.850),
    ('Mushrooms', 7.0, 12.0, 'kg', 'Walk-in cooler', '1 case = 5 kg', 12.0, 7.0, 0.920),
    ('Bell Peppers', 6.0, 10.0, 'kg', 'Walk-in cooler', '1 case = 10 kg', 10.0, 6.0, 0.880),
    ('Black Olives', 4.0, 6.0, 'kg', 'Walk-in cooler', '1 case = 5 kg', 6.0, 4.0, 1.000),
    ('Spinach', 3.0, 5.0, 'kg', 'Walk-in cooler', '1 case = 2 kg', 5.0, 3.0, 0.850),
    ('Arugula', 1.5, 2.5, 'kg', 'Walk-in cooler', '1 case = 1 kg', 2.5, 1.5, 0.900),
    ('Pepperoni', 9.0, 14.0, 'kg', 'Walk-in cooler', '1 case = 5 kg', 14.0, 9.0, 1.000),
    ('Italian Sausage', 10.0, 16.0, 'kg', 'Walk-in cooler', '1 case = 10 kg', 16.0, 10.0, 0.900),
    ('Grilled Chicken', 7.0, 12.0, 'kg', 'Walk-in cooler', '1 case = 5 kg', 12.0, 7.0, 0.850),
    ('Prosciutto', 2.0, 3.5, 'kg', 'Walk-in cooler', '1 case = 3 kg', 3.5, 2.0, 1.000),
    ('Anchovies', 80.0, 120.0, 'ea', 'Walk-in cooler', '1 case = 100 ea', 120.0, 80.0, 1.000)
) AS seed(item_name, quantity, par_quantity, par_unit, location, conversion, desired_level, opening_quantity, yield_factor)
JOIN restaurants r ON r.name = 'Carmel'
JOIN items item ON item.name = seed.item_name
WHERE NOT EXISTS (
    SELECT 1 FROM item_stock existing
    WHERE existing.restaurant_id = r.id AND existing.item_id = item.id
);

INSERT INTO supplier_contract_items (
    supplier_contract_id, item_id, agreed_unit_cost, vendor_sku, vendor_name, currency
)
SELECT contract.id,
       item.id,
       seed.agreed_unit_cost,
       seed.vendor_sku,
       seed.vendor_name,
       'USD'
FROM (VALUES
    ('00 Pizza Flour', 'Golden Gate Dry Goods', 1.18, 'GG-FLR00', 'Artisan 00 Flour'),
    ('Semolina Flour', 'Golden Gate Dry Goods', 1.35, 'GG-SEM', 'Golden Semolina'),
    ('All-Purpose Flour', 'Golden Gate Dry Goods', 0.92, 'GG-APF', 'Kitchen All-Purpose Flour'),
    ('Active Dry Yeast', 'Golden Gate Dry Goods', 12.40, 'GG-YST', 'Instant Dry Yeast'),
    ('Fine Sea Salt', 'Golden Gate Dry Goods', 1.10, 'GG-SLT', 'Mediterranean Sea Salt'),
    ('Granulated Sugar', 'Golden Gate Dry Goods', 1.05, 'GG-SGR', 'Cane Sugar'),
    ('Extra Virgin Olive Oil', 'Golden Gate Dry Goods', 13.20, 'GG-EVOO', 'Cold-Pressed Olive Oil'),
    ('Spaghetti', 'Golden Gate Dry Goods', 2.35, 'GG-SPAG', 'Bronze-Cut Spaghetti'),
    ('Penne', 'Golden Gate Dry Goods', 2.20, 'GG-PENN', 'Rigati Penne'),
    ('Fettuccine', 'Golden Gate Dry Goods', 2.60, 'GG-FETT', 'Egg-Free Fettuccine'),
    ('Rigatoni', 'Golden Gate Dry Goods', 2.45, 'GG-RIG', 'Bronze-Cut Rigatoni'),
    ('Panko Breadcrumbs', 'Golden Gate Dry Goods', 3.15, 'GG-PANK', 'Japanese-Style Panko'),
    ('Mozzarella', 'Bellagio Cheese Company', 8.90, 'BC-MOZZ', 'Low-Moisture Mozzarella'),
    ('Fresh Mozzarella', 'Bellagio Cheese Company', 11.80, 'BC-FMOZZ', 'Fresh Buffalo-Style Mozzarella'),
    ('Parmesan', 'Bellagio Cheese Company', 18.50, 'BC-PARM', '24-Month Parmesan'),
    ('Ricotta', 'Bellagio Cheese Company', 7.40, 'BC-RIC', 'Whole-Milk Ricotta'),
    ('Pecorino Romano', 'Bellagio Cheese Company', 21.20, 'BC-PEC', 'Pecorino Romano DOP'),
    ('Heavy Cream', 'Bellagio Cheese Company', 5.60, 'BC-CREAM', 'Heavy Whipping Cream'),
    ('Butter', 'Bellagio Cheese Company', 9.80, 'BC-BUTTER', 'Cultured Unsalted Butter'),
    ('Eggs', 'Bellagio Cheese Company', 0.32, 'BC-EGG', 'Large Free-Range Eggs'),
    ('Crushed Tomatoes', 'Sunset Valley Produce', 2.70, 'SV-CTOM', 'San Marzano-Style Crushed Tomatoes'),
    ('Tomato Paste', 'Sunset Valley Produce', 3.10, 'SV-TPASTE', 'Double-Concentrated Tomato Paste'),
    ('Roma Tomatoes', 'Sunset Valley Produce', 3.40, 'SV-ROMA', 'Fresh Roma Tomatoes'),
    ('Garlic', 'Sunset Valley Produce', 7.80, 'SV-GARLIC', 'Peeled Fresh Garlic'),
    ('Yellow Onions', 'Sunset Valley Produce', 1.35, 'SV-YONION', 'Yellow Cooking Onions'),
    ('Red Onions', 'Sunset Valley Produce', 1.60, 'SV-RONION', 'Red Pizza Onions'),
    ('Fresh Basil', 'Sunset Valley Produce', 16.00, 'SV-BASIL', 'Living Basil'),
    ('Mushrooms', 'Sunset Valley Produce', 6.20, 'SV-MUSH', 'Sliced Cremini Mushrooms'),
    ('Bell Peppers', 'Sunset Valley Produce', 4.30, 'SV-PEPPER', 'Mixed Bell Peppers'),
    ('Black Olives', 'Sunset Valley Produce', 5.10, 'SV-OLIVE', 'Sliced Black Olives'),
    ('Spinach', 'Sunset Valley Produce', 7.20, 'SV-SPIN', 'Baby Spinach'),
    ('Arugula', 'Sunset Valley Produce', 11.40, 'SV-ARUG', 'Wild Arugula'),
    ('Pepperoni', 'Bay City Proteins', 12.80, 'BCP-PEP', 'Double-Pepperoni Stick'),
    ('Italian Sausage', 'Bay City Proteins', 10.40, 'BCP-SAUS', 'Hot Italian Sausage'),
    ('Grilled Chicken', 'Bay City Proteins', 13.90, 'BCP-CHIX', 'Grilled Chicken Breast'),
    ('Prosciutto', 'Bay City Proteins', 28.50, 'BCP-PROS', 'Prosciutto Crudo'),
    ('Anchovies', 'Bay City Proteins', 0.55, 'BCP-ANCH', 'Salt-Packed Anchovy Fillets')
) AS seed(item_name, supplier_name, agreed_unit_cost, vendor_sku, vendor_name)
JOIN items item ON item.name = seed.item_name
JOIN suppliers supplier ON supplier.name = seed.supplier_name
JOIN supplier_contracts contract
  ON contract.supplier_id = supplier.id
 AND contract.restaurant_id = (SELECT id FROM restaurants WHERE name = 'Carmel')
WHERE NOT EXISTS (
    SELECT 1 FROM supplier_contract_items existing
    WHERE existing.supplier_contract_id = contract.id AND existing.item_id = item.id
);

INSERT INTO employees (
    restaurant_id, employee_number, name, email, phone, role, pay_type,
    pay_rate, currency, hire_date, active
)
SELECT r.id,
       seed.employee_number,
       seed.name,
       seed.email,
       seed.phone,
       seed.role,
       seed.pay_type,
       seed.pay_rate,
       'USD',
       seed.hire_date,
       true
FROM (VALUES
    ('E001', 'Tony Moretti', 'tony@carmel.example', '(831) 555-0101', 'Owner / General Manager', 'salary', 1450.00, DATE '2023-04-01'),
    ('E002', 'Elena Rossi', 'elena@carmel.example', '(831) 555-0102', 'Head Chef', 'salary', 1180.00, DATE '2023-06-15'),
    ('E003', 'Marco Bianchi', 'marco@carmel.example', '(831) 555-0103', 'Sous Chef', 'hourly', 27.50, DATE '2024-02-01'),
    ('E004', 'Danny Caruso', 'danny@carmel.example', '(831) 555-0104', 'Pizza Cook', 'hourly', 24.00, DATE '2024-05-20'),
    ('E005', 'Priya Nair', 'priya@carmel.example', '(831) 555-0105', 'Line Cook', 'hourly', 22.50, DATE '2024-08-10'),
    ('E006', 'Sofia Alvarez', 'sofia@carmel.example', '(831) 555-0106', 'Server', 'hourly', 19.50, DATE '2024-03-12'),
    ('E007', 'Liam Chen', 'liam@carmel.example', '(831) 555-0107', 'Server', 'hourly', 19.50, DATE '2024-09-01'),
    ('E008', 'Nora Whitfield', 'nora@carmel.example', '(831) 555-0108', 'Host / Server', 'hourly', 18.50, DATE '2025-01-20'),
    ('E009', 'Jordan Ellis', 'jordan@carmel.example', '(831) 555-0109', 'Dishwasher / Prep', 'hourly', 18.00, DATE '2025-04-01')
) AS seed(employee_number, name, email, phone, role, pay_type, pay_rate, hire_date)
JOIN restaurants r ON r.name = 'Carmel'
WHERE NOT EXISTS (
    SELECT 1 FROM employees existing
    WHERE existing.restaurant_id = r.id AND existing.employee_number = seed.employee_number
);

COMMIT;
