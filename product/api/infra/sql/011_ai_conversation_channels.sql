ALTER TABLE ai_conversations
    DROP CONSTRAINT ai_conversations_channel_check;

ALTER TABLE ai_conversations
    ALTER COLUMN channel TYPE VARCHAR(40),
    ALTER COLUMN channel SET DEFAULT 'chat';

ALTER TABLE ai_conversations
    ADD CONSTRAINT ai_conversations_channel_check
    CHECK (channel IN ('chat', 'voice', 'document_upload'));

ALTER TABLE invoice_items
    ADD COLUMN IF NOT EXISTS unit VARCHAR(24) NOT NULL DEFAULT 'ea';
