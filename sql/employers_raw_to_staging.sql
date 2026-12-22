CREATE OR REPLACE TABLE staging.employers AS
SELECT
	employer_id,
	name,
	industry,
	size_category
FROM raw.employers