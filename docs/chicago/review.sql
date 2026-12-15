-- source_rows is a DuckDB view of the original six text columns.
-- Keep case and whitespace intact for exact comparisons.
CREATE TEMP TABLE variants AS
SELECT trim("VOUCHER NUMBER") AS voucher, source_rows.*, count(*) AS copies
FROM source_rows
WHERE trim("VOUCHER NUMBER") <> ''
  AND try_strptime(trim("CHECK DATE"), '%m/%d/%Y') IS NOT NULL
GROUP BY ALL;

CREATE TEMP TABLE review AS
WITH grouped AS (
 SELECT voucher, count(*) AS variants, sum(copies) AS records,
        count(*) FILTER (WHERE copies > 1) AS repeated_groups,
        sum(copies - 1) AS extra
 FROM variants GROUP BY voucher HAVING sum(copies)>1
)
SELECT *, CASE WHEN variants=1 THEN 'identical_only'
               WHEN repeated_groups>0 THEN 'mixed'
               ELSE 'different_only' END AS pattern
FROM grouped;
