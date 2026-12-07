DO $$
BEGIN
    ALTER TABLE supplier_contract_items
        ADD COLUMN IF NOT EXISTS vendor_sku VARCHAR(80),
        ADD COLUMN IF NOT EXISTS vendor_name VARCHAR(180);

    ALTER TABLE uploaded_documents
        ADD COLUMN IF NOT EXISTS source_channel VARCHAR(40) NOT NULL DEFAULT 'upload';

    IF to_regclass('public.accounting_item_locations') IS NOT NULL THEN
        UPDATE item_stock stock
        SET location = locations.storage_location
        FROM accounting_item_locations locations
        WHERE locations.restaurant_id = stock.restaurant_id
          AND locations.item_id = stock.item_id
          AND stock.location <> locations.storage_location;

        DROP TABLE accounting_item_locations;
    END IF;

    IF to_regclass('public.item_vendor_mappings') IS NOT NULL THEN
        INSERT INTO supplier_contracts (supplier_id, restaurant_id, name, start_date, status)
        SELECT mapping.supplier_id,
               mapping.restaurant_id,
               'Vendor mapping terms',
               CURRENT_DATE,
               CASE WHEN mapping.active THEN 'active' ELSE 'inactive' END
        FROM item_vendor_mappings mapping
        WHERE NOT EXISTS (
            SELECT 1
            FROM supplier_contracts contract
            WHERE contract.supplier_id = mapping.supplier_id
              AND contract.restaurant_id = mapping.restaurant_id
        );

        INSERT INTO supplier_contract_items (
            supplier_contract_id, item_id, agreed_unit_cost, vendor_sku, vendor_name
        )
        SELECT contract.id,
               mapping.item_id,
               0,
               mapping.vendor_sku,
               mapping.vendor_name
        FROM item_vendor_mappings mapping
        JOIN supplier_contracts contract
          ON contract.supplier_id = mapping.supplier_id
         AND contract.restaurant_id = mapping.restaurant_id
        ON CONFLICT (supplier_contract_id, item_id) DO UPDATE
        SET vendor_sku = COALESCE(EXCLUDED.vendor_sku, supplier_contract_items.vendor_sku),
            vendor_name = COALESCE(EXCLUDED.vendor_name, supplier_contract_items.vendor_name);

        DROP TABLE item_vendor_mappings;
    END IF;

    IF to_regclass('public.invoice_documents') IS NOT NULL THEN
        ALTER TABLE uploaded_documents
            ADD COLUMN IF NOT EXISTS source_channel VARCHAR(40) NOT NULL DEFAULT 'upload';

        INSERT INTO uploaded_documents (
            restaurant_id, source, source_channel, filename, content_type, size_bytes,
            classification, classification_confidence, classification_data,
            extraction_method, extraction_data, target_table, target_id
        )
        SELECT invoice.restaurant_id,
               'accounting',
               document.source_channel,
               document.filename,
               document.content_type,
               document.size_bytes,
               'invoice',
               1,
               '{}',
               document.extraction_method,
               document.extracted_data,
               'invoices',
               document.invoice_id
        FROM invoice_documents document
        LEFT JOIN invoices invoice ON invoice.id = document.invoice_id
        WHERE NOT EXISTS (
            SELECT 1
            FROM uploaded_documents uploaded
            WHERE uploaded.target_table = 'invoices'
              AND uploaded.target_id = document.invoice_id
              AND uploaded.filename = document.filename
        );

        DROP TABLE invoice_documents;
    END IF;
END
$$;
