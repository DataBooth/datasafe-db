CREATE TABLE IF NOT EXISTS masking_rules (
    column_name VARCHAR,
    masking_type VARCHAR,  -- e.g., INITIAL, HASH, ROUND
    param INTEGER  -- Optional parameter, e.g., rounding interval
)