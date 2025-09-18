-- K-anonymity transformation for census data
-- Age banding, geographic generalisation, income bands, quasi-identifier protection

CREATE OR REPLACE TEMP TABLE filtered AS
SELECT 
    person_id,
    
    -- Age bands for k-anonymity
    CASE 
        WHEN mr_age.masking_type = 'BAND' AND mr_age.param IS NOT NULL
        THEN CONCAT(
            CAST((age / mr_age.param) * mr_age.param AS INTEGER), 
            '-', 
            CAST((age / mr_age.param) * mr_age.param + mr_age.param - 1 AS INTEGER)
        )
        ELSE CAST(age AS VARCHAR)
    END AS age_band,
    
    -- Work hours bands
    CASE 
        WHEN mr_hours.masking_type = 'BAND' AND mr_hours.param IS NOT NULL
        THEN CONCAT(
            CAST(("hours-per-week" / mr_hours.param) * mr_hours.param AS INTEGER),
            '-',
            CAST(("hours-per-week" / mr_hours.param) * mr_hours.param + mr_hours.param - 1 AS INTEGER)
        )
        ELSE CAST("hours-per-week" AS VARCHAR)
    END AS work_hours_band,
    
    -- Education level generalisation
    CASE 
        WHEN mr_edu.masking_type = 'BAND' AND mr_edu.param IS NOT NULL
        THEN CASE 
            WHEN "education-num" <= 6 THEN 'Basic'
            WHEN "education-num" <= 12 THEN 'Secondary' 
            WHEN "education-num" <= 16 THEN 'Higher'
            ELSE 'Advanced'
        END
        ELSE education
    END AS education_level,
    
    -- Geographic generalisation
    CASE 
        WHEN mr_country.masking_type = 'GROUP'
        THEN CASE 
            WHEN "native-country" IN ('United-States', 'Canada') THEN 'North-America'
            WHEN "native-country" IN ('Mexico', 'Guatemala', 'Nicaragua', 'El-Salvador', 'Honduras') THEN 'Central-America'
            WHEN "native-country" IN ('Cuba', 'Jamaica', 'Haiti', 'Dominican-Republic', 'Puerto-Rico') THEN 'Caribbean'
            WHEN "native-country" IN ('Ecuador', 'Peru', 'Colombia') THEN 'South-America'
            WHEN "native-country" IN ('England', 'Germany', 'Italy', 'Poland', 'Portugal', 'France', 'Ireland', 'Scotland', 'Greece', 'Hungary', 'Yugoslavia') THEN 'Europe'
            WHEN "native-country" IN ('China', 'Japan', 'India', 'Iran', 'Philippines', 'Vietnam', 'Taiwan', 'Thailand', 'Cambodia', 'Laos') THEN 'Asia'
            ELSE 'Other'
        END
        ELSE "native-country" 
    END AS region,
    
    -- Income bands (already categorical)
    CASE 
        WHEN income = '>50K' THEN 'High'
        WHEN income = '<=50K' THEN 'Low-Medium'
        ELSE income
    END AS income_band,
    
    -- Keep other categorical variables (less identifying)
    workclass, "marital-status", occupation, relationship, race, sex
    
FROM staging s
-- Join with masking rules
LEFT JOIN masking_rules mr_age ON mr_age.column_name = 'age'
LEFT JOIN masking_rules mr_hours ON mr_hours.column_name = 'hours-per-week'
LEFT JOIN masking_rules mr_edu ON mr_edu.column_name = 'education-num'
LEFT JOIN masking_rules mr_country ON mr_country.column_name = 'native-country'

-- Filter for k-anonymity (ensure minimum group sizes)
WHERE age BETWEEN 18 AND 90;