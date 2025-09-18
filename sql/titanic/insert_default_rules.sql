INSERT INTO masking_rules
SELECT * FROM (VALUES
    ('Name', 'INITIAL', NULL),
    ('Age', 'ROUND', 5)
) AS t(column_name, masking_type, param)
WHERE NOT EXISTS (SELECT 1 FROM masking_rules)