-- Default HIPAA-style masking rules for heart disease dataset
-- Age bands, rounded medical measurements

INSERT INTO masking_rules
SELECT * FROM (VALUES
    ('age', 'BAND', 10),           -- Age bands: 30-39, 40-49, etc.
    ('trestbps', 'ROUND', 10),     -- Blood pressure rounded to nearest 10
    ('chol', 'ROUND', 25),         -- Cholesterol rounded to nearest 25
    ('thalach', 'ROUND', 10),      -- Max heart rate rounded to nearest 10
    ('oldpeak', 'ROUND', 1)        -- ST depression rounded to nearest 1
) AS t(column_name, masking_type, param)
WHERE NOT EXISTS (SELECT 1 FROM masking_rules);