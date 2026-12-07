-- ChefVision product schema
-- PostgreSQL 16+

CREATE TABLE restaurants (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name VARCHAR(160) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE items (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name VARCHAR(180) NOT NULL,
    category VARCHAR(80) NOT NULL DEFAULT 'Uncategorized',
    base_unit VARCHAR(24) NOT NULL,
    description TEXT,
    active BOOLEAN NOT NULL DEFAULT true,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (name)
);

CREATE TABLE item_stock (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    restaurant_id BIGINT NOT NULL REFERENCES restaurants(id),
    item_id BIGINT NOT NULL REFERENCES items(id),
    quantity NUMERIC(18, 4) NOT NULL DEFAULT 0 CHECK (quantity >= 0),
    par_quantity NUMERIC(18, 4) NOT NULL DEFAULT 0 CHECK (par_quantity >= 0),
    par_unit VARCHAR(24) NOT NULL DEFAULT '',
    location VARCHAR(60) NOT NULL DEFAULT 'Main kitchen',
    conversion VARCHAR(60) NOT NULL DEFAULT '',
    desired_level NUMERIC(18, 4) NOT NULL DEFAULT 0 CHECK (desired_level >= 0),
    opening_quantity NUMERIC(18, 4) NOT NULL DEFAULT 0 CHECK (opening_quantity >= 0),
    yield_factor NUMERIC(8, 4) NOT NULL DEFAULT 1 CHECK (yield_factor > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (restaurant_id, item_id)
);

CREATE TABLE suppliers (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name VARCHAR(180) NOT NULL,
    email VARCHAR(254),
    phone VARCHAR(40),
    active BOOLEAN NOT NULL DEFAULT true,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE supplier_contracts (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    supplier_id BIGINT NOT NULL REFERENCES suppliers(id),
    restaurant_id BIGINT NOT NULL REFERENCES restaurants(id),
    name VARCHAR(180) NOT NULL,
    start_date DATE NOT NULL,
    end_date DATE,
    payment_terms VARCHAR(120),
    status VARCHAR(24) NOT NULL DEFAULT 'active',
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (end_date IS NULL OR end_date >= start_date)
);

CREATE TABLE supplier_contract_items (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    supplier_contract_id BIGINT NOT NULL REFERENCES supplier_contracts(id),
    item_id BIGINT NOT NULL REFERENCES items(id),
    agreed_unit_cost NUMERIC(18, 4) NOT NULL CHECK (agreed_unit_cost >= 0),
    vendor_sku VARCHAR(80),
    vendor_name VARCHAR(180),
    currency CHAR(3) NOT NULL DEFAULT 'USD',
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (supplier_contract_id, item_id)
);

CREATE TABLE purchase_orders (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    restaurant_id BIGINT NOT NULL REFERENCES restaurants(id),
    supplier_id BIGINT NOT NULL REFERENCES suppliers(id),
    supplier_contract_id BIGINT REFERENCES supplier_contracts(id),
    order_number VARCHAR(60) NOT NULL UNIQUE,
    status VARCHAR(24) NOT NULL DEFAULT 'draft',
    order_date DATE NOT NULL DEFAULT CURRENT_DATE,
    expected_date DATE,
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE purchase_order_items (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    purchase_order_id BIGINT NOT NULL REFERENCES purchase_orders(id),
    item_id BIGINT NOT NULL REFERENCES items(id),
    quantity_ordered NUMERIC(18, 4) NOT NULL CHECK (quantity_ordered > 0),
    quantity_invoiced NUMERIC(18, 4) NOT NULL DEFAULT 0 CHECK (quantity_invoiced >= 0),
    ordered_unit_cost NUMERIC(18, 4) NOT NULL CHECK (ordered_unit_cost >= 0),
    currency CHAR(3) NOT NULL DEFAULT 'USD',
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (purchase_order_id, item_id)
);

CREATE TABLE invoices (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    restaurant_id BIGINT NOT NULL REFERENCES restaurants(id),
    supplier_id BIGINT NOT NULL REFERENCES suppliers(id),
    purchase_order_id BIGINT REFERENCES purchase_orders(id),
    invoice_number VARCHAR(80) NOT NULL,
    status VARCHAR(24) NOT NULL DEFAULT 'received',
    invoice_date DATE NOT NULL,
    due_date DATE,
    subtotal NUMERIC(18, 2) NOT NULL DEFAULT 0 CHECK (subtotal >= 0),
    tax NUMERIC(18, 2) NOT NULL DEFAULT 0 CHECK (tax >= 0),
    total NUMERIC(18, 2) NOT NULL DEFAULT 0 CHECK (total >= 0),
    currency CHAR(3) NOT NULL DEFAULT 'USD',
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (restaurant_id, supplier_id, invoice_number)
);

-- Invoice lines are also the receiving event. A posted invoice creates a
-- positive item_transactions row and updates item_stock.
CREATE TABLE invoice_items (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    invoice_id BIGINT NOT NULL REFERENCES invoices(id),
    item_id BIGINT NOT NULL REFERENCES items(id),
    purchase_order_item_id BIGINT REFERENCES purchase_order_items(id),
    quantity NUMERIC(18, 4) NOT NULL CHECK (quantity > 0),
    unit_cost NUMERIC(18, 4) NOT NULL CHECK (unit_cost >= 0),
    line_total NUMERIC(18, 2) NOT NULL,
    currency CHAR(3) NOT NULL DEFAULT 'USD',
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (invoice_id, item_id, unit_cost)
);

CREATE TABLE item_costs (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    restaurant_id BIGINT NOT NULL REFERENCES restaurants(id),
    item_id BIGINT NOT NULL REFERENCES items(id),
    supplier_id BIGINT REFERENCES suppliers(id),
    invoice_item_id BIGINT UNIQUE REFERENCES invoice_items(id),
    unit_cost NUMERIC(18, 4) NOT NULL CHECK (unit_cost >= 0),
    source VARCHAR(80) NOT NULL DEFAULT '',
    currency CHAR(3) NOT NULL DEFAULT 'USD',
    effective_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TYPE item_transaction_type AS ENUM (
    'purchase',
    'sale_usage',
    'waste',
    'count_adjustment',
    'return',
    'correction'
);

CREATE TABLE item_transactions (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    restaurant_id BIGINT NOT NULL REFERENCES restaurants(id),
    item_id BIGINT NOT NULL REFERENCES items(id),
    transaction_type item_transaction_type NOT NULL,
    quantity_delta NUMERIC(18, 4) NOT NULL,
    reason VARCHAR(180),
    invoice_item_id BIGINT REFERENCES invoice_items(id),
    inventory_count_id BIGINT,
    customer_receipt_item_id BIGINT,
    menu_item_id BIGINT,
    unit_cost NUMERIC(18, 4) NOT NULL DEFAULT 0 CHECK (unit_cost >= 0),
    reference VARCHAR(120) NOT NULL DEFAULT '',
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (quantity_delta <> 0)
);

CREATE TABLE uploaded_documents (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    restaurant_id BIGINT REFERENCES restaurants(id),
    source VARCHAR(40) NOT NULL DEFAULT 'accounting',
    source_channel VARCHAR(40) NOT NULL DEFAULT 'upload',
    filename TEXT NOT NULL,
    content_type TEXT,
    size_bytes BIGINT NOT NULL DEFAULT 0 CHECK (size_bytes >= 0),
    classification VARCHAR(60) NOT NULL DEFAULT 'asis',
    classification_confidence NUMERIC(5, 4),
    classification_data JSONB NOT NULL DEFAULT '{}',
    extraction_method VARCHAR(40) NOT NULL DEFAULT 'reducto',
    extraction_data JSONB NOT NULL DEFAULT '{}',
    target_table VARCHAR(80),
    target_id BIGINT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE inventory_counts (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    restaurant_id BIGINT NOT NULL REFERENCES restaurants(id),
    count_number VARCHAR(60) NOT NULL UNIQUE,
    status VARCHAR(24) NOT NULL DEFAULT 'draft',
    sheet_name VARCHAR(120) NOT NULL DEFAULT '',
    created_by VARCHAR(120) NOT NULL DEFAULT '',
    counted_at TIMESTAMPTZ,
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE inventory_count_lines (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    inventory_count_id BIGINT NOT NULL REFERENCES inventory_counts(id),
    item_id BIGINT NOT NULL REFERENCES items(id),
    system_quantity NUMERIC(18, 4) NOT NULL,
    counted_quantity NUMERIC(18, 4),
    variance NUMERIC(18, 4) GENERATED ALWAYS AS (counted_quantity - system_quantity) STORED,
    item_transaction_id BIGINT REFERENCES item_transactions(id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (inventory_count_id, item_id)
);

ALTER TABLE item_transactions
    ADD CONSTRAINT item_transactions_inventory_count_fk
    FOREIGN KEY (inventory_count_id) REFERENCES inventory_counts(id);

CREATE TABLE recipes (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    restaurant_id BIGINT NOT NULL REFERENCES restaurants(id),
    name VARCHAR(180) NOT NULL,
    category VARCHAR(80),
    price NUMERIC(18, 2) NOT NULL DEFAULT 0 CHECK (price >= 0),
    active BOOLEAN NOT NULL DEFAULT true,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (restaurant_id, name)
);

CREATE TABLE recipe_items (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    recipe_id BIGINT NOT NULL REFERENCES recipes(id),
    item_id BIGINT NOT NULL REFERENCES items(id),
    quantity NUMERIC(18, 4) NOT NULL CHECK (quantity > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (recipe_id, item_id)
);

CREATE TABLE customer_receipts (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    restaurant_id BIGINT NOT NULL REFERENCES restaurants(id),
    receipt_number VARCHAR(80) NOT NULL,
    business_date DATE NOT NULL,
    channel VARCHAR(40) NOT NULL DEFAULT 'in_person',
    closed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (restaurant_id, receipt_number)
);

CREATE TABLE customer_receipt_items (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_receipt_id BIGINT NOT NULL REFERENCES customer_receipts(id),
    recipe_id BIGINT NOT NULL REFERENCES recipes(id),
    quantity NUMERIC(18, 4) NOT NULL CHECK (quantity > 0),
    gross_price NUMERIC(18, 2) NOT NULL CHECK (gross_price >= 0),
    discount NUMERIC(18, 2) NOT NULL DEFAULT 0 CHECK (discount >= 0),
    net_price NUMERIC(18, 2) NOT NULL CHECK (net_price >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (customer_receipt_id, recipe_id)
);

ALTER TABLE item_transactions
    ADD CONSTRAINT item_transactions_customer_receipt_item_fk
    FOREIGN KEY (customer_receipt_item_id) REFERENCES customer_receipt_items(id);

ALTER TABLE item_transactions
    ADD CONSTRAINT item_transactions_menu_item_fk
    FOREIGN KEY (menu_item_id) REFERENCES recipes(id);

CREATE TABLE audit_log (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    table_name VARCHAR(80) NOT NULL,
    record_id BIGINT NOT NULL,
    action VARCHAR(12) NOT NULL,
    old_data JSONB,
    new_data JSONB,
    changed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_item_stock_restaurant ON item_stock(restaurant_id);
CREATE INDEX idx_item_transactions_item_time ON item_transactions(item_id, occurred_at);
CREATE INDEX idx_invoice_items_item ON invoice_items(item_id);
CREATE INDEX idx_receipt_items_recipe ON customer_receipt_items(recipe_id);
CREATE INDEX idx_recipe_items_item ON recipe_items(item_id);

CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DO $$
DECLARE
    table_name TEXT;
BEGIN
    FOREACH table_name IN ARRAY ARRAY[
        'restaurants', 'items', 'item_stock', 'suppliers', 'supplier_contracts',
        'purchase_orders', 'purchase_order_items', 'invoices', 'invoice_items',
        'inventory_counts', 'inventory_count_lines', 'recipes', 'recipe_items',
        'customer_receipts', 'customer_receipt_items'
    ]
    LOOP
        EXECUTE format(
            'CREATE TRIGGER %I_set_updated_at BEFORE UPDATE ON %I
             FOR EACH ROW EXECUTE FUNCTION set_updated_at()',
            table_name,
            table_name
        );
    END LOOP;
END;
$$;

CREATE OR REPLACE FUNCTION audit_record_change()
RETURNS TRIGGER AS $$
BEGIN
    INSERT INTO audit_log (table_name, record_id, action, old_data, new_data)
    VALUES (
        TG_TABLE_NAME,
        COALESCE(NEW.id, OLD.id),
        TG_OP,
        to_jsonb(OLD),
        to_jsonb(NEW)
    );
    RETURN COALESCE(NEW, OLD);
END;
$$ LANGUAGE plpgsql;

DO $$
DECLARE
    table_name TEXT;
BEGIN
    FOREACH table_name IN ARRAY ARRAY[
        'items', 'item_stock', 'supplier_contracts', 'purchase_orders',
        'purchase_order_items', 'invoices', 'invoice_items', 'inventory_counts',
        'inventory_count_lines', 'recipes', 'recipe_items'
    ]
    LOOP
        EXECUTE format(
            'CREATE TRIGGER %I_audit AFTER INSERT OR UPDATE OR DELETE ON %I
             FOR EACH ROW EXECUTE FUNCTION audit_record_change()',
            table_name,
            table_name
        );
    END LOOP;
END;
$$;
