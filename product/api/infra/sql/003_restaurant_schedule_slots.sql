-- Restaurant operating windows and 15-minute shift slots

ALTER TABLE shifts
    DROP CONSTRAINT IF EXISTS shifts_start_time_check,
    DROP CONSTRAINT IF EXISTS shifts_end_time_check;

ALTER TABLE shifts
    ADD CONSTRAINT shifts_start_time_check
    CHECK (EXTRACT(MINUTE FROM start_time)::int % 15 = 0),
    ADD CONSTRAINT shifts_end_time_check
    CHECK (EXTRACT(MINUTE FROM end_time)::int % 15 = 0);

CREATE TABLE IF NOT EXISTS restaurant_timings (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    restaurant_id BIGINT NOT NULL REFERENCES restaurants(id),
    timing_date DATE NOT NULL,
    open_time TIME NOT NULL,
    close_time TIME NOT NULL,
    available BOOLEAN NOT NULL DEFAULT true,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (restaurant_id, timing_date)
);

CREATE INDEX IF NOT EXISTS idx_restaurant_timings_date
    ON restaurant_timings(restaurant_id, timing_date);
