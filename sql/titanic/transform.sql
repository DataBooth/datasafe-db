-- Transform Titanic data with masking rules from configuration
-- This template applies GDPR-compliant data masking and filtering
-- PassengerId is just dataset data (arbitrary integer), no masking needed

CREATE OR REPLACE TEMP TABLE filtered AS
SELECT 
    -- Apply masking rules from masking_rules table  
    CASE 
        WHEN mr_name.masking_type = 'INITIAL' THEN CONCAT(SUBSTR(Name, 1, 1), '***')
        WHEN mr_name.masking_type = 'HASH' THEN MD5(Name)
        ELSE Name 
    END AS masked_name,
    
    CASE 
        WHEN mr_age.masking_type = 'ROUND' AND mr_age.param IS NOT NULL 
        THEN ROUND(Age / mr_age.param) * mr_age.param
        ELSE Age 
    END AS masked_age,
    
    -- Keep other columns as-is
    PassengerId,
    Sex,
    Survived,
    Pclass,
    Fare
FROM staging s
-- Join with masking rules for Name
LEFT JOIN masking_rules mr_name ON mr_name.column_name = 'Name'
-- Join with masking rules for Age  
LEFT JOIN masking_rules mr_age ON mr_age.column_name = 'Age'
-- Apply age filter from config
WHERE Age > {min_age};
