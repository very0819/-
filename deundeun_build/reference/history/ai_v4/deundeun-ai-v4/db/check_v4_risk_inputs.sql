-- Read-only inventory for the v4 risk-input view on the current search path.
WITH expected(position, column_name) AS (
    VALUES
        (1, 'household_id'),
        (2, 'risk_model_type'),
        (3, 'age'),
        (4, 'age_band'),
        (5, 'household_size'),
        (6, 'household_size_band'),
        (7, 'income_band'),
        (8, 'self_rated_health'),
        (9, 'voucher_balance'),
        (10, 'adult_model_eligible'),
        (11, 'sos_active')
), risk_view AS (
    SELECT to_regclass('v_household_risk_inputs') AS relation_id
)
SELECT expected.column_name,
       CASE
           WHEN risk_view.relation_id IS NULL THEN 'VIEW_MISSING'
           WHEN column_definition.attname IS NULL THEN 'COLUMN_MISSING'
           ELSE 'PRESENT'
       END AS check_result,
       format_type(column_definition.atttypid, column_definition.atttypmod) AS data_type
FROM expected
CROSS JOIN risk_view
LEFT JOIN pg_attribute AS column_definition
    ON column_definition.attrelid = risk_view.relation_id
   AND column_definition.attname = expected.column_name
   AND column_definition.attnum > 0
   AND NOT column_definition.attisdropped
ORDER BY expected.position;
