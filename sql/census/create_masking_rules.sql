-- Create masking rules table for census/demographic data
-- K-anonymity and quasi-identifier protection

CREATE TABLE IF NOT EXISTS masking_rules (
    column_name VARCHAR,
    masking_type VARCHAR,  -- e.g., BAND, GROUP, SUPPRESS
    param INTEGER  -- Optional parameter for banding
);