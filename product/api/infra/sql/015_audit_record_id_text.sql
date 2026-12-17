-- AI and document records use UUID primary keys, while legacy audit rows use
-- numeric IDs. Store the identifier in its text form so the shared audit trigger
-- can record every table without a type mismatch.

BEGIN;

ALTER TABLE audit_log
    ALTER COLUMN record_id TYPE TEXT USING record_id::text;

CREATE OR REPLACE FUNCTION audit_record_change()
RETURNS TRIGGER AS $$
BEGIN
    INSERT INTO audit_log (
        table_name, record_id, action, old_data, new_data,
        restaurant_id, user_id, request_id, actor_external_id
    )
    VALUES (
        TG_TABLE_NAME,
        COALESCE(NEW.id, OLD.id)::text,
        TG_OP,
        to_jsonb(OLD),
        to_jsonb(NEW),
        app_current_restaurant_id(),
        app_current_user_id(),
        app_current_request_id(),
        app_current_external_user_id()
    );
    RETURN COALESCE(NEW, OLD);
END;
$$ LANGUAGE plpgsql;

COMMIT;
