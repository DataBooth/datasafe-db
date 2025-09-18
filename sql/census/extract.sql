-- Extract adult census data with synthetic person IDs
-- Clean column names and add unique identifiers

CREATE OR REPLACE TEMP TABLE staging AS
SELECT 
    ROW_NUMBER() OVER () as person_id,  -- Synthetic person ID
    {columns}
FROM {reader_func}('{dataset_url}');