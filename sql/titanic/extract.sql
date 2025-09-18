-- Extract data from Titanic CSV dataset
-- This SQL template uses validated substitution variables from TOML config

CREATE OR REPLACE TEMP TABLE staging AS
SELECT {columns}
FROM {reader_func}('{dataset_url}');
