-- Load transformed and masked data into permanent users table
-- This creates the final table for GDPR-compliant analysis

CREATE OR REPLACE TABLE users AS
SELECT * FROM filtered;