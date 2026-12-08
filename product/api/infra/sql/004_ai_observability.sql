-- AI observability: conversations, traces, spans, scores, and artifacts

CREATE TABLE ai_conversations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    restaurant_id BIGINT REFERENCES restaurants(id),
    employee_id BIGINT REFERENCES employees(id),
    channel VARCHAR(40) NOT NULL DEFAULT 'chat'
        CHECK (channel IN ('chat', 'voice', 'document_upload')),
    title TEXT,
    metadata JSONB NOT NULL DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE ai_messages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    conversation_id UUID NOT NULL REFERENCES ai_conversations(id) ON DELETE CASCADE,
    role VARCHAR(12) NOT NULL
        CHECK (role IN ('user', 'assistant', 'system', 'tool')),
    content TEXT,
    artifact_ids UUID[] NOT NULL DEFAULT '{}',
    audio_url TEXT,
    transcript TEXT,
    metadata JSONB NOT NULL DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE ai_artifacts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    conversation_id UUID REFERENCES ai_conversations(id) ON DELETE SET NULL,
    kind VARCHAR(16) NOT NULL
        CHECK (kind IN ('audio', 'transcript', 'image', 'document', 'other')),
    url TEXT NOT NULL,
    content_type TEXT,
    size_bytes BIGINT CHECK (size_bytes IS NULL OR size_bytes >= 0),
    metadata JSONB NOT NULL DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE ai_traces (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    conversation_id UUID REFERENCES ai_conversations(id) ON DELETE SET NULL,
    input_message_id UUID REFERENCES ai_messages(id) ON DELETE SET NULL,
    output_message_id UUID REFERENCES ai_messages(id) ON DELETE SET NULL,
    input_artifact_ids UUID[] NOT NULL DEFAULT '{}',
    output_artifact_ids UUID[] NOT NULL DEFAULT '{}',
    status VARCHAR(12) NOT NULL DEFAULT 'running'
        CHECK (status IN ('running', 'success', 'error')),
    environment VARCHAR(40) NOT NULL DEFAULT 'development',
    app_version VARCHAR(60),
    started_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMPTZ,
    latency_ms INTEGER CHECK (latency_ms IS NULL OR latency_ms >= 0),
    metadata JSONB NOT NULL DEFAULT '{}'
);

CREATE TABLE ai_spans (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    trace_id UUID NOT NULL REFERENCES ai_traces(id) ON DELETE CASCADE,
    parent_span_id UUID REFERENCES ai_spans(id) ON DELETE CASCADE,
    input_artifact_ids UUID[] NOT NULL DEFAULT '{}',
    output_artifact_ids UUID[] NOT NULL DEFAULT '{}',
    span_kind VARCHAR(16) NOT NULL
        CHECK (span_kind IN (
            'workflow', 'stt', 'llm', 'tool',
            'retrieval', 'tts', 'guardrail', 'custom'
        )),
    name TEXT NOT NULL,
    status VARCHAR(12) NOT NULL DEFAULT 'running'
        CHECK (status IN ('running', 'success', 'error')),
    input JSONB,
    output JSONB,
    error JSONB,
    model TEXT,
    provider TEXT,
    prompt_tokens INTEGER CHECK (prompt_tokens IS NULL OR prompt_tokens >= 0),
    completion_tokens INTEGER CHECK (completion_tokens IS NULL OR completion_tokens >= 0),
    total_tokens INTEGER CHECK (total_tokens IS NULL OR total_tokens >= 0),
    cost_usd NUMERIC(12, 6) CHECK (cost_usd IS NULL OR cost_usd >= 0),
    started_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMPTZ,
    latency_ms INTEGER CHECK (latency_ms IS NULL OR latency_ms >= 0),
    metadata JSONB NOT NULL DEFAULT '{}'
);

CREATE TABLE ai_scores (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    trace_id UUID REFERENCES ai_traces(id) ON DELETE CASCADE,
    span_id UUID REFERENCES ai_spans(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    value NUMERIC(12, 4),
    source VARCHAR(12) NOT NULL DEFAULT 'user'
        CHECK (source IN ('user', 'system', 'evaluator')),
    comment TEXT,
    metadata JSONB NOT NULL DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE ai_artifact_versions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    artifact_id UUID NOT NULL REFERENCES ai_artifacts(id) ON DELETE CASCADE,
    version_number INTEGER NOT NULL CHECK (version_number > 0),
    parent_version_id UUID REFERENCES ai_artifact_versions(id),
    url TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    metadata JSONB NOT NULL DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (artifact_id, version_number)
);

CREATE INDEX idx_ai_conversations_restaurant
    ON ai_conversations(restaurant_id, created_at DESC);

CREATE INDEX idx_ai_messages_conversation
    ON ai_messages(conversation_id, created_at);

CREATE INDEX idx_ai_messages_artifacts
    ON ai_messages USING GIN (artifact_ids);

CREATE INDEX idx_ai_artifacts_conversation
    ON ai_artifacts(conversation_id, created_at DESC);

CREATE INDEX idx_ai_artifacts_kind
    ON ai_artifacts(kind, created_at DESC);

CREATE INDEX idx_ai_traces_conversation
    ON ai_traces(conversation_id, started_at DESC);

CREATE INDEX idx_ai_traces_status
    ON ai_traces(status, started_at DESC);

CREATE INDEX idx_ai_traces_input_artifacts
    ON ai_traces USING GIN (input_artifact_ids);

CREATE INDEX idx_ai_traces_output_artifacts
    ON ai_traces USING GIN (output_artifact_ids);

CREATE INDEX idx_ai_spans_trace
    ON ai_spans(trace_id, started_at);

CREATE INDEX idx_ai_spans_kind
    ON ai_spans(trace_id, span_kind);

CREATE INDEX idx_ai_spans_input_artifacts
    ON ai_spans USING GIN (input_artifact_ids);

CREATE INDEX idx_ai_spans_output_artifacts
    ON ai_spans USING GIN (output_artifact_ids);

CREATE INDEX idx_ai_scores_trace
    ON ai_scores(trace_id, created_at DESC);

CREATE INDEX idx_ai_scores_span
    ON ai_scores(span_id, created_at DESC);

CREATE INDEX idx_ai_artifact_versions_artifact
    ON ai_artifact_versions(artifact_id, version_number DESC);

CREATE TRIGGER ai_conversations_set_updated_at
    BEFORE UPDATE ON ai_conversations
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
