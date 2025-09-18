-- Create masking rules table for healthcare data
-- HIPAA-compliant de-identification rules

CREATE TABLE IF NOT EXISTS masking_rules (
    column_name VARCHAR,
    masking_type VARCHAR,  -- e.g., BAND, ROUND, SUPPRESS
    param INTEGER  -- Optional parameter for banding/rounding
);