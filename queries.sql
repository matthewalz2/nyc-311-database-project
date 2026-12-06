-- QUERY 1 — Single-table aggregation (GROUP BY)
SELECT
    agency_code,
    COUNT(*) AS total_requests
FROM public.requests
GROUP BY agency_code
ORDER BY total_requests DESC;


-- QUERY 2 — INNER JOIN
SELECT
    ct.complaint_type,
    COUNT(*) AS total_requests
FROM public.requests AS r
INNER JOIN public.complaint_types AS ct
    ON r.complaint_type_id = ct.complaint_type_id
GROUP BY ct.complaint_type
ORDER BY total_requests DESC
LIMIT 10;


-- QUERY 3 — LEFT JOIN
SELECT
    b.borough_name,
    COUNT(r.unique_key) AS total_requests
FROM public.boroughs AS b
LEFT JOIN public.requests AS r
    ON b.borough_id = r.borough_id
GROUP BY b.borough_name
ORDER BY total_requests DESC;


-- QUERY 4 — Window function (RANK)
SELECT
    agency_code,
    COUNT(*) AS total_requests,
    RANK() OVER (
        ORDER BY COUNT(*) DESC
    ) AS agency_rank
FROM public.requests
GROUP BY agency_code
ORDER BY agency_rank;


-- QUERY 5 — Common Table Expression (CTE)
WITH agency_counts AS (
    SELECT
        agency_code,
        COUNT(*) AS total_requests
    FROM public.requests
    GROUP BY agency_code
)
SELECT *
FROM agency_counts
WHERE total_requests > (
    SELECT AVG(total_requests)
    FROM agency_counts
)
ORDER BY total_requests DESC;


-- QUERY 6 — Derived metric (ALTER TABLE + UPDATE)
ALTER TABLE public.requests
ADD COLUMN IF NOT EXISTS resolution_hours NUMERIC;

UPDATE public.requests
SET resolution_hours =
    EXTRACT(EPOCH FROM (closed_date - created_date)) / 3600
WHERE resolution_hours IS NULL
  AND closed_date IS NOT NULL
  AND closed_date >= created_date;

-- Show 10 examples that have valid resolution_hours values
SELECT
    unique_key,
    created_date,
    closed_date,
    ROUND(resolution_hours, 2) AS resolution_hours
FROM public.requests
WHERE resolution_hours IS NOT NULL
LIMIT 10;


-- QUERY 7 — Index-usage demonstration (EXPLAIN before/after)
CREATE TABLE IF NOT EXISTS public.requests_benchmark AS
SELECT unique_key, agency_code, created_date
FROM public.requests
WHERE created_date >= '2025-01-01'
  AND created_date < '2025-02-01';

-- Baseline: remove benchmark-table indexes, leaving production indexes alone.
DROP INDEX IF EXISTS public.idx_benchmark_date;
DROP INDEX IF EXISTS public.idx_benchmark_composite;
DROP INDEX IF EXISTS public.idx_benchmark_brin;
ANALYZE public.requests_benchmark;

-- Before indexing:
EXPLAIN (ANALYZE, BUFFERS)
SELECT COUNT(*)
FROM public.requests_benchmark
WHERE agency_code = 'HPD'
  AND created_date >= '2025-01-15'
  AND created_date < '2025-01-16';

-- Add a B-tree index on the date column:
CREATE INDEX idx_benchmark_date
ON public.requests_benchmark (created_date);
ANALYZE public.requests_benchmark;

-- After indexing (same query):
EXPLAIN (ANALYZE, BUFFERS)
SELECT COUNT(*)
FROM public.requests_benchmark
WHERE agency_code = 'HPD'
  AND created_date >= '2025-01-15'
  AND created_date < '2025-01-16';


-- QUERY 8 — Create a standard SQL view
CREATE OR REPLACE VIEW public.requests_by_status AS
SELECT
    status,
    COUNT(*) AS total_requests
FROM public.requests
GROUP BY status;

SELECT *
FROM public.requests_by_status
ORDER BY total_requests DESC;
