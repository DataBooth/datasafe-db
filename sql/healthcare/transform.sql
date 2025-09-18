-- HIPAA-compliant transformation for heart disease data
-- Age banding, medical measurement rounding, k-anonymity considerations

CREATE OR REPLACE TEMP TABLE filtered AS
SELECT 
    patient_id,
    
    -- Age bands for de-identification
    CASE 
        WHEN mr_age.masking_type = 'BAND' AND mr_age.param IS NOT NULL
        THEN CONCAT(
            CAST((age / mr_age.param) * mr_age.param AS INTEGER), 
            '-', 
            CAST((age / mr_age.param) * mr_age.param + mr_age.param - 1 AS INTEGER)
        )
        ELSE CAST(age AS VARCHAR)
    END AS age_band,
    
    -- Rounded blood pressure  
    CASE 
        WHEN mr_bp.masking_type = 'ROUND' AND mr_bp.param IS NOT NULL
        THEN ROUND(trestbps / mr_bp.param) * mr_bp.param
        ELSE trestbps
    END AS masked_bp,
    
    -- Rounded cholesterol
    CASE 
        WHEN mr_chol.masking_type = 'ROUND' AND mr_chol.param IS NOT NULL  
        THEN ROUND(chol / mr_chol.param) * mr_chol.param
        ELSE chol
    END AS masked_chol,
    
    -- Rounded max heart rate
    CASE 
        WHEN mr_hr.masking_type = 'ROUND' AND mr_hr.param IS NOT NULL
        THEN ROUND(thalach / mr_hr.param) * mr_hr.param  
        ELSE thalach
    END AS masked_heart_rate,
    
    -- Keep categorical variables (already de-identified)
    sex, cp, fbs, restecg, exang, slope, ca, thal, target
    
FROM staging s
-- Join with masking rules
LEFT JOIN masking_rules mr_age ON mr_age.column_name = 'age'
LEFT JOIN masking_rules mr_bp ON mr_bp.column_name = 'trestbps'  
LEFT JOIN masking_rules mr_chol ON mr_chol.column_name = 'chol'
LEFT JOIN masking_rules mr_hr ON mr_hr.column_name = 'thalach'

-- Remove outliers for k-anonymity (optional filter)
WHERE age BETWEEN 25 AND 80 
  AND trestbps BETWEEN 80 AND 200
  AND chol BETWEEN 100 AND 600;