-- Extract heart disease data from UCI repository
-- Add synthetic patient IDs for HIPAA compliance

CREATE OR REPLACE TEMP TABLE staging AS
SELECT 
    ROW_NUMBER() OVER () as patient_id,  -- Synthetic patient ID
    {columns}
FROM {reader_func}('{dataset_url}');