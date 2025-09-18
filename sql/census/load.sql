-- Load k-anonymous census data into users table
-- Final table for demographic analysis with privacy protection

CREATE OR REPLACE TABLE users AS  
SELECT * FROM filtered;