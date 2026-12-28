-- Additive migration: add optional external store fields for retail/affiliate feeds.
ALTER TABLE garments
    ADD COLUMN IF NOT EXISTS product_url VARCHAR(500) NULL,
    ADD COLUMN IF NOT EXISTS brand VARCHAR(80) NULL,
    ADD COLUMN IF NOT EXISTS price_inr INTEGER NULL;
