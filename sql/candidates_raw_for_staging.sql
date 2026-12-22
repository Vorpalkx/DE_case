CREATE OR REPLACE TABLE staging.candidates AS
SELECT
	candidate_id,
	city,
	registered_at
FROM raw.candidates