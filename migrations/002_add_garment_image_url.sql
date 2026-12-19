-- Additive migration: add optional garment product image URL for VTON360.
ALTER TABLE garments
    ADD COLUMN IF NOT EXISTS image_url VARCHAR(500) NULL;
