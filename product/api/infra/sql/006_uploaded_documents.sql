CREATE TABLE IF NOT EXISTS uploaded_documents (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    restaurant_id BIGINT REFERENCES restaurants(id),
    source VARCHAR(40) NOT NULL DEFAULT 'accounting',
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
