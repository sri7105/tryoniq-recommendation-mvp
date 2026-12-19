-- TryOnIQ Recommendation MVP: Initial PostgreSQL Schema
-- Stores only consent metadata, derived attributes, user overrides, catalog, and feedback.
-- Never stores uploaded photos or raw pixels.

CREATE TABLE IF NOT EXISTS garments (
    id UUID PRIMARY KEY,
    sku VARCHAR(80) NOT NULL UNIQUE,
    name VARCHAR(160) NOT NULL,
    category VARCHAR(32) NOT NULL,
    color_hex VARCHAR(7) NOT NULL,
    silhouette VARCHAR(32) NOT NULL,
    waistline VARCHAR(32) NOT NULL,
    neckline VARCHAR(32) NOT NULL,
    sleeve_type VARCHAR(32) NOT NULL,
    fabric_weight_gsm INTEGER NULL,
    occasions JSONB NOT NULL,
    active BOOLEAN NOT NULL DEFAULT TRUE,
    source VARCHAR(64) NOT NULL DEFAULT 'curated_demo',
    attribute_notes TEXT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_garments_category ON garments (category);

CREATE TABLE IF NOT EXISTS user_profiles (
    id UUID PRIMARY KEY,
    age_18_or_over_confirmed BOOLEAN NOT NULL,
    consent_version VARCHAR(40) NOT NULL,
    consented_at TIMESTAMPTZ NOT NULL,
    preferred_occasions JSONB NOT NULL DEFAULT '[]'::jsonb,
    preferred_colors JSONB NOT NULL DEFAULT '[]'::jsonb,
    chest_cm DOUBLE PRECISION NULL,
    waist_cm DOUBLE PRECISION NULL,
    hips_cm DOUBLE PRECISION NULL,
    skin_undertone VARCHAR(32) NULL,
    skin_depth VARCHAR(32) NULL,
    skin_seasons JSONB NULL,
    skin_confidence DOUBLE PRECISION NULL,
    skin_confirmed BOOLEAN NOT NULL DEFAULT FALSE,
    palette_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    body_type VARCHAR(40) NULL,
    body_type_confidence DOUBLE PRECISION NULL,
    body_type_confirmed BOOLEAN NOT NULL DEFAULT FALSE,
    body_shape_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    body_type_override VARCHAR(40) NULL,
    undertone_override VARCHAR(32) NULL,
    depth_override VARCHAR(32) NULL,
    season_override VARCHAR(32) NULL,
    face_shape_override VARCHAR(32) NULL,
    face_shape_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS taste_preferences (
    id SERIAL PRIMARY KEY,
    user_id UUID NOT NULL REFERENCES user_profiles(id) ON DELETE CASCADE,
    feature_key VARCHAR(120) NOT NULL,
    weight DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_taste_user_feature UNIQUE (user_id, feature_key)
);

CREATE INDEX IF NOT EXISTS ix_taste_preferences_user_id ON taste_preferences (user_id);

CREATE TABLE IF NOT EXISTS feedback_events (
    id UUID PRIMARY KEY,
    user_id UUID NOT NULL REFERENCES user_profiles(id) ON DELETE CASCADE,
    garment_id UUID NOT NULL REFERENCES garments(id) ON DELETE CASCADE,
    feedback_type VARCHAR(32) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_feedback_events_user_id ON feedback_events (user_id);
CREATE INDEX IF NOT EXISTS ix_feedback_events_garment_id ON feedback_events (garment_id);
