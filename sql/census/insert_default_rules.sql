-- Default k-anonymity masking rules for census data
-- Age bands, geographic generalisation, income bands

INSERT INTO masking_rules
SELECT * FROM (VALUES
    ('age', 'BAND', 5),                    -- Age bands: 25-29, 30-34, etc.
    ('hours-per-week', 'BAND', 10),        -- Work hours bands
    ('education-num', 'BAND', 3),          -- Education level bands
    ('capital-gain', 'SUPPRESS', 1000),    -- Suppress if < threshold 
    ('capital-loss', 'SUPPRESS', 1000),    -- Suppress if < threshold
    ('native-country', 'GROUP', NULL)      -- Geographic generalisation
) AS t(column_name, masking_type, param)
WHERE NOT EXISTS (SELECT 1 FROM masking_rules);