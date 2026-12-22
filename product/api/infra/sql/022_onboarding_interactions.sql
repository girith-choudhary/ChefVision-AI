-- Raw onboarding interaction log.
--
-- One row per (user, restaurant, step). The combination is the record key: the
-- restaurant shell is created and linked to the user when they sign up, and
-- the step identifies which onboarding level the response belongs to. Raw
-- payloads live in responses so the onboarding flow can change without schema
-- changes; canonical restaurant and employee rows are projected by the API.
--
-- Apply after 021_onboarding_customers.sql.

BEGIN;

SELECT set_config('app.bypass_rls', 'on', true);

CREATE TABLE IF NOT EXISTS onboarding_interactions (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    restaurant_id BIGINT NOT NULL REFERENCES restaurants(id) ON DELETE CASCADE,
    step VARCHAR(64) NOT NULL,
    responses JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT onboarding_interactions_user_restaurant_step_key
        UNIQUE (user_id, restaurant_id, step),
    CONSTRAINT onboarding_interactions_membership_fk
        FOREIGN KEY (user_id, restaurant_id)
        REFERENCES restaurant_memberships (user_id, restaurant_id)
        ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_onboarding_interactions_user_restaurant
    ON onboarding_interactions (user_id, restaurant_id, updated_at DESC);

ALTER TABLE onboarding_interactions ENABLE ROW LEVEL SECURITY;
ALTER TABLE onboarding_interactions FORCE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS tenant_isolation ON onboarding_interactions;
CREATE POLICY tenant_isolation ON onboarding_interactions
    USING (user_id = app_current_user_id() OR app_rls_bypassed())
    WITH CHECK (user_id = app_current_user_id() OR app_rls_bypassed());

-- Completion is derived from onboarding_interactions, so the transitional
-- users.onboarding_status column is no longer needed.
ALTER TABLE users DROP COLUMN IF EXISTS onboarding_status;

COMMIT;
