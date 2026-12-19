-- Run all at once in a new Query Tool tab after migration and verification.
-- Writes are rolled back. Export the single final result as CSV.
BEGIN;

CREATE TEMP VIEW hs_raw_doctors AS
SELECT DISTINCT replace(lower(trim(payload #>> '{provider,name}')), 'dr. ', 'dr ') AS doctor
FROM public.visit_logs_raw
WHERE created_at >= TIMESTAMP '2026-07-01' AND created_at < TIMESTAMP '2026-10-01'
  AND payload @> '{"clinical_assessment":{"symptoms":["Mild Insomnia"],
       "prescriptions":[{"medication":"Oxycodone"}]}}'::jsonb;

CREATE TEMP VIEW hs_rel_doctors AS
SELECT DISTINCT d.doctor_name AS doctor
FROM healthsync.visit v
JOIN healthsync.doctor d USING (doctor_id)
WHERE v.created_at >= TIMESTAMP '2026-07-01' AND v.created_at < TIMESTAMP '2026-10-01'
  AND EXISTS (
      SELECT 1 FROM healthsync.visit_symptom vs JOIN healthsync.symptom s USING (symptom_id)
      WHERE vs.log_id = v.log_id AND s.symptom_name = 'Mild Insomnia'
  )
  AND EXISTS (
      SELECT 1 FROM healthsync.prescription p JOIN healthsync.medication m USING (medication_id)
      WHERE p.log_id = v.log_id AND m.medication_name = 'Oxycodone'
  );

CREATE TEMP TABLE hs_batch ON COMMIT DROP AS
SELECT gen_random_uuid() AS log_id, created_at, payload
FROM public.visit_logs_raw ORDER BY log_id LIMIT 5000;

CREATE TEMP TABLE hs_plans (
    run integer,
    test text,
    plan jsonb
);

DO $$
DECLARE
    j integer;
    k integer;
    n integer;
    p jsonb;
    test_names text[] := ARRAY['Read JSON GIN','Read relational','Write JSON GIN','Write via trigger'];
    statements text[] := ARRAY[
        'SELECT * FROM hs_raw_doctors',
        'SELECT * FROM hs_rel_doctors',
        'INSERT INTO public.visit_logs_raw (log_id, created_at, payload) SELECT * FROM hs_batch',
        'INSERT INTO public.visit_logs (log_id, created_at, payload) SELECT * FROM hs_batch'
    ];
BEGIN
    IF EXISTS ((SELECT doctor FROM hs_raw_doctors EXCEPT SELECT doctor FROM hs_rel_doctors)
        UNION ALL (SELECT doctor FROM hs_rel_doctors EXCEPT SELECT doctor FROM hs_raw_doctors)) THEN
        RAISE EXCEPTION 'The analytics result sets differ';
    END IF;
    IF (SELECT count(*) FROM hs_batch) <> 5000 THEN
        RAISE EXCEPTION 'The benchmark batch must contain 5,000 payloads';
    END IF;
    -- The result-set check warms both read paths. Alternate order for three measured trials.
    FOR j IN 1..3 LOOP
        FOR k IN 1..4 LOOP
            n := CASE WHEN j % 2 = 1 THEN k WHEN k % 2 = 1 THEN k+1 ELSE k-1 END;
            IF n <= 2 THEN
                EXECUTE 'EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) ' || statements[n] INTO p;
            ELSE
                BEGIN
                    EXECUTE 'EXPLAIN (ANALYZE, BUFFERS, WAL, FORMAT JSON) ' || statements[n] INTO p;
                    -- PL/pgSQL keeps p but rolls back the tested write in this subtransaction.
                    RAISE SQLSTATE 'P8901';
                EXCEPTION WHEN SQLSTATE 'P8901' THEN
                    NULL;
                END;
            END IF;
            INSERT INTO hs_plans VALUES (j, test_names[n], p);
        END LOOP;
    END LOOP;
END;
$$;

COMMIT;

WITH RECURSIVE nodes AS (
    SELECT run, test, plan -> 0 -> 'Plan' AS node FROM hs_plans
    UNION ALL
    SELECT nodes.run, nodes.test, child.node
    FROM nodes CROSS JOIN LATERAL jsonb_array_elements(
        COALESCE(nodes.node -> 'Plans', '[]'::jsonb)
    ) child(node)
), node_memory AS (
    SELECT run, test,
           max(GREATEST(
               CASE WHEN node ->> 'Sort Space Type' = 'Memory'
                    THEN (node ->> 'Sort Space Used')::numeric END,
               (node ->> 'Peak Memory Usage')::numeric
           )) AS max_reported_node_kb
    FROM nodes GROUP BY run, test
), stats AS (
    SELECT p.run, p.test, (plan -> 0 ->> 'Execution Time')::numeric AS execution_ms,
           (plan -> 0 -> 'Plan' ->> 'Total Cost')::numeric AS total_cost,
           n.max_reported_node_kb,
           (plan -> 0 -> 'Plan' ->> 'Shared Hit Blocks')::bigint AS shared_hits,
           (plan -> 0 -> 'Plan' ->> 'Shared Read Blocks')::bigint AS shared_reads,
           (plan -> 0 -> 'Plan' ->> 'WAL Bytes')::bigint AS wal_bytes,
           p.plan
    FROM hs_plans p JOIN node_memory n USING (run, test)
)
SELECT run, test, execution_ms, total_cost, max_reported_node_kb, shared_hits, shared_reads, wal_bytes,
       (SELECT count(*) FROM hs_raw_doctors) AS matching_doctors,
       (SELECT count(*) FROM healthsync.visit) AS total_visits,
       plan
FROM stats
ORDER BY run, test;
