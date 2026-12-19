-- Run after 01_migrate.sql. The mock inserts are rolled back.
BEGIN;
DO $$
DECLARE
    new_id uuid;
    sparse_id uuid;
    payload_base jsonb := '{
        "patient":{"first_name":"HealthSync","last_name":"Trial","dob":"2000-01-01"},
        "provider":{"name":"DR. GREGORY HOUSE","specialty":"General Practice"}
    }'::jsonb;
BEGIN
    IF (SELECT count(*) FROM public.visit_logs_raw) <> 500000
       OR (SELECT count(*) FROM healthsync.visit) <> 500000
       OR EXISTS (
           SELECT log_id, created_at FROM public.visit_logs_raw
           EXCEPT SELECT log_id, created_at FROM healthsync.visit
       ) THEN
        RAISE EXCEPTION 'Backfill does not match the 500,000 source visits';
    END IF;
    IF (SELECT count(*) FROM healthsync.doctor) <> 25 THEN
        RAISE EXCEPTION 'Provider aliases were not combined as expected';
    END IF;
    IF (SELECT sum(jsonb_array_length(payload #> '{clinical_assessment,symptoms}'))
        FROM public.visit_logs_raw) <> (SELECT count(*) FROM healthsync.visit_symptom)
       OR (SELECT sum(jsonb_array_length(payload #> '{clinical_assessment,prescriptions}'))
           FROM public.visit_logs_raw) <> (SELECT count(*) FROM healthsync.prescription) THEN
        RAISE EXCEPTION 'Shredded child row totals do not match the source arrays';
    END IF;

    INSERT INTO public.visit_logs (payload)
    VALUES (payload_base || '{
        "clinical_assessment":{
            "symptoms":["Headache","Headache"],
            "prescriptions":[{"medication":"Ibuprofen","dosage":"5mg","refills":0}]
        }
    }'::jsonb) RETURNING log_id INTO new_id;

    INSERT INTO public.visit_logs (payload) VALUES (payload_base)
    RETURNING log_id INTO sparse_id;

    IF (SELECT count(*) FROM healthsync.visit_symptom WHERE log_id = new_id) <> 2
       OR (SELECT count(*) FROM healthsync.prescription WHERE log_id = new_id) <> 1
       OR (SELECT payload #>> '{clinical_assessment,prescriptions,0,dosage}'
           FROM public.visit_logs WHERE log_id = new_id) IS DISTINCT FROM '5mg'
       OR (SELECT payload ? 'clinical_assessment' FROM public.visit_logs
           WHERE log_id = sparse_id) IS DISTINCT FROM false
       OR (SELECT count(*) FROM healthsync.patient WHERE first_name = 'HealthSync'
           AND last_name = 'Trial' AND dob = DATE '2000-01-01') <> 1 THEN
        RAISE EXCEPTION 'Legacy insert or reconstructed read failed';
    END IF;

    BEGIN
        INSERT INTO public.visit_logs (payload)
        VALUES (jsonb_set(payload_base, '{patient,first_name}', '"Rejected"'::jsonb) ||
                '{"clinical_assessment":{"symptoms":["Headache"],"prescriptions":[
                  {"medication":"Ibuprofen","dosage":"5mg","refills":-1}]}}'::jsonb);
        RAISE EXCEPTION 'Expected the invalid refill count to fail';
    EXCEPTION WHEN check_violation THEN
        NULL;
    END;
    IF EXISTS (SELECT 1 FROM healthsync.patient
               WHERE first_name = 'Rejected' AND last_name = 'Trial') THEN
        RAISE EXCEPTION 'Invalid insert left a partial patient behind';
    END IF;
    RAISE NOTICE 'PASS: 500,000 backfilled visits, provider deduplication, legacy inserts, missing paths and rollback';
END;
$$;
ROLLBACK;
