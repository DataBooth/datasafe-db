-- Load de-identified healthcare data into users table
-- HIPAA-compliant final table for analysis

CREATE OR REPLACE TABLE users AS  
SELECT * FROM filtered;