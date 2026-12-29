-- Additive migration: store source dataset season tag (e.g. Summer, Winter, Fall, Spring).
ALTER TABLE garments
    ADD COLUMN IF NOT EXISTS weather_season VARCHAR(32) NULL;
