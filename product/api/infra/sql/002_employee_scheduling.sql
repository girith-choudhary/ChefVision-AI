-- Employees, shifts, schedule assignments, and timesheets

CREATE TABLE employees (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    restaurant_id BIGINT NOT NULL REFERENCES restaurants(id),
    employee_number VARCHAR(40) NOT NULL,
    name VARCHAR(180) NOT NULL,
    email VARCHAR(254),
    phone VARCHAR(40),
    role VARCHAR(80) NOT NULL,
    pay_type VARCHAR(16) NOT NULL DEFAULT 'hourly',
    pay_rate NUMERIC(18, 2) NOT NULL DEFAULT 0 CHECK (pay_rate >= 0),
    currency CHAR(3) NOT NULL DEFAULT 'USD',
    hire_date DATE,
    termination_date DATE,
    active BOOLEAN NOT NULL DEFAULT true,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (restaurant_id, employee_number),
    CHECK (termination_date IS NULL OR hire_date IS NULL OR termination_date >= hire_date)
);

CREATE TABLE shifts (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    restaurant_id BIGINT NOT NULL REFERENCES restaurants(id),
    shift_date DATE NOT NULL,
    start_time TIME NOT NULL,
    end_time TIME NOT NULL,
    ends_next_day BOOLEAN NOT NULL DEFAULT false,
    label VARCHAR(120),
    status VARCHAR(24) NOT NULL DEFAULT 'scheduled',
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (id, shift_date),
    CHECK (EXTRACT(MINUTE FROM start_time)::int % 15 = 0),
    CHECK (EXTRACT(MINUTE FROM end_time)::int % 15 = 0),
    CHECK (
        (ends_next_day AND end_time <= start_time)
        OR (NOT ends_next_day AND end_time > start_time)
    )
);

CREATE TABLE employee_schedules (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    employee_id BIGINT NOT NULL REFERENCES employees(id),
    shift_id BIGINT NOT NULL,
    scheduled_date DATE NOT NULL,
    status VARCHAR(24) NOT NULL DEFAULT 'scheduled',
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (employee_id, scheduled_date),
    FOREIGN KEY (shift_id, scheduled_date) REFERENCES shifts(id, shift_date)
);

CREATE TYPE timesheet_event_type AS ENUM (
    'clock_in',
    'clock_out'
);

CREATE TABLE timesheets (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    employee_id BIGINT NOT NULL REFERENCES employees(id),
    event_type timesheet_event_type NOT NULL,
    event_at TIMESTAMPTZ NOT NULL,
    source VARCHAR(60) NOT NULL DEFAULT 'manual',
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_employees_restaurant ON employees(restaurant_id);
CREATE INDEX idx_shifts_restaurant_date ON shifts(restaurant_id, shift_date);
CREATE INDEX idx_employee_schedules_date ON employee_schedules(scheduled_date);
CREATE INDEX idx_timesheets_employee_time ON timesheets(employee_id, event_at);

DO $$
DECLARE
    table_name TEXT;
BEGIN
    FOREACH table_name IN ARRAY ARRAY[
        'employees', 'shifts', 'employee_schedules'
    ]
    LOOP
        EXECUTE format(
            'CREATE TRIGGER %I_set_updated_at BEFORE UPDATE ON %I
             FOR EACH ROW EXECUTE FUNCTION set_updated_at()',
            table_name,
            table_name
        );

        EXECUTE format(
            'CREATE TRIGGER %I_audit AFTER INSERT OR UPDATE OR DELETE ON %I
             FOR EACH ROW EXECUTE FUNCTION audit_record_change()',
            table_name,
            table_name
        );
    END LOOP;
END;
$$;
