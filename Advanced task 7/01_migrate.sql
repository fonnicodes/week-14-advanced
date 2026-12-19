-- Run once after loading the course seed. PostgreSQL 18.
BEGIN;

ALTER TABLE public.visit_logs RENAME TO visit_logs_raw;
CREATE SCHEMA healthsync;
SET LOCAL search_path = healthsync, public;

CREATE TABLE patient (
    patient_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    first_name text NOT NULL,
    last_name text NOT NULL,
    dob date NOT NULL,
    UNIQUE (first_name, last_name, dob)
);

CREATE TABLE doctor (
    doctor_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    doctor_name text NOT NULL UNIQUE,
    specialty text
);

CREATE TABLE symptom (
    symptom_id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    symptom_name text NOT NULL UNIQUE
);

CREATE TABLE medication (
    medication_id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    medication_name text NOT NULL UNIQUE
);

CREATE TABLE visit (
    log_id uuid PRIMARY KEY,
    created_at timestamp,
    patient_id bigint NOT NULL REFERENCES patient,
    doctor_id bigint NOT NULL REFERENCES doctor,
    has_assessment boolean NOT NULL
);

CREATE TABLE visit_symptom (
    log_id uuid REFERENCES visit,
    position integer CHECK (position > 0),
    symptom_id integer NOT NULL REFERENCES symptom,
    PRIMARY KEY (log_id, position)
);

CREATE TABLE prescription (
    log_id uuid REFERENCES visit,
    position integer CHECK (position > 0),
    medication_id integer NOT NULL REFERENCES medication,
    dosage text,
    refills integer CHECK (refills >= 0),
    PRIMARY KEY (log_id, position)
);

-- Reconstruct the known fields on legacy reads; the raw archive is not used.
CREATE VIEW public.visit_logs AS
SELECT v.log_id, v.created_at,
       jsonb_build_object(
           'patient', jsonb_build_object('first_name', p.first_name, 'last_name', p.last_name, 'dob', p.dob),
           'provider', jsonb_build_object('name', d.doctor_name, 'specialty', d.specialty)
       ) ||
       CASE WHEN v.has_assessment THEN
           jsonb_build_object('clinical_assessment', jsonb_build_object(
               'symptoms', COALESCE((
                   SELECT jsonb_agg(s.symptom_name ORDER BY vs.position)
                   FROM visit_symptom vs JOIN symptom s USING (symptom_id)
                   WHERE vs.log_id = v.log_id
               ), '[]'::jsonb),
               'prescriptions', COALESCE((
                   SELECT jsonb_agg(jsonb_build_object('medication', m.medication_name,
                       'dosage', r.dosage, 'refills', r.refills) ORDER BY r.position)
                   FROM prescription r JOIN medication m USING (medication_id)
                   WHERE r.log_id = v.log_id
               ), '[]'::jsonb)
           ))
       ELSE '{}'::jsonb END AS payload
FROM visit v
JOIN patient p USING (patient_id)
JOIN doctor d USING (doctor_id);

ALTER VIEW public.visit_logs ALTER COLUMN log_id SET DEFAULT gen_random_uuid();
ALTER VIEW public.visit_logs ALTER COLUMN created_at SET DEFAULT CURRENT_TIMESTAMP;

CREATE FUNCTION healthsync.shred_visit()
RETURNS trigger LANGUAGE plpgsql
SET search_path = healthsync, pg_catalog
AS $$
DECLARE
    first_nm text := NEW.payload #>> '{patient,first_name}';
    last_nm text := NEW.payload #>> '{patient,last_name}';
    birth date := (NEW.payload #>> '{patient,dob}')::date;
    provider text := replace(lower(trim(NEW.payload #>> '{provider,name}')), 'dr. ', 'dr ');
    assessment jsonb := NEW.payload -> 'clinical_assessment';
    symptoms jsonb := assessment -> 'symptoms';
    prescriptions jsonb := assessment -> 'prescriptions';
    p_id bigint;
    d_id bigint;
BEGIN
    IF NEW.payload IS NULL OR jsonb_typeof(NEW.payload) <> 'object'
       OR nullif(btrim(first_nm), '') IS NULL OR nullif(btrim(last_nm), '') IS NULL
       OR birth IS NULL OR nullif(provider, '') IS NULL THEN
        RAISE EXCEPTION 'A visit requires a patient name, date of birth, and provider name'
            USING ERRCODE = '23514';
    END IF;
    IF (assessment IS NOT NULL AND jsonb_typeof(assessment) NOT IN ('object','null'))
       OR (symptoms IS NOT NULL AND jsonb_typeof(symptoms) NOT IN ('array','null'))
       OR (prescriptions IS NOT NULL AND jsonb_typeof(prescriptions) NOT IN ('array','null')) THEN
        RAISE EXCEPTION 'Invalid assessment object or array' USING ERRCODE = '23514';
    END IF;
    IF jsonb_typeof(symptoms) IS DISTINCT FROM 'array' THEN symptoms := '[]'::jsonb; END IF;
    IF jsonb_typeof(prescriptions) IS DISTINCT FROM 'array' THEN prescriptions := '[]'::jsonb; END IF;
    IF EXISTS (SELECT 1 FROM jsonb_array_elements(symptoms) AS x(value)
               WHERE jsonb_typeof(x.value) <> 'string' OR btrim(x.value #>> '{}') = '')
       OR EXISTS (SELECT 1 FROM jsonb_array_elements(prescriptions) AS x(value)
                  WHERE jsonb_typeof(x.value) <> 'object'
                     OR jsonb_typeof(x.value -> 'medication') IS DISTINCT FROM 'string'
                     OR btrim(x.value ->> 'medication') = '') THEN
        RAISE EXCEPTION 'Invalid symptom or medication entry' USING ERRCODE = '23514';
    END IF;

    SELECT patient_id INTO p_id FROM patient
    WHERE (first_name, last_name, dob) = (first_nm, last_nm, birth);
    IF NOT FOUND THEN
        INSERT INTO patient (first_name, last_name, dob) VALUES (first_nm, last_nm, birth)
        ON CONFLICT (first_name, last_name, dob) DO NOTHING RETURNING patient_id INTO p_id;
        IF p_id IS NULL THEN
            SELECT patient_id INTO STRICT p_id FROM patient
            WHERE (first_name, last_name, dob) = (first_nm, last_nm, birth);
        END IF;
    END IF;
    SELECT doctor_id INTO d_id FROM doctor WHERE doctor_name = provider;
    IF NOT FOUND THEN
        INSERT INTO doctor (doctor_name, specialty)
        VALUES (provider, NEW.payload #>> '{provider,specialty}')
        ON CONFLICT (doctor_name) DO NOTHING RETURNING doctor_id INTO d_id;
        IF d_id IS NULL THEN
            SELECT doctor_id INTO STRICT d_id FROM doctor WHERE doctor_name = provider;
        END IF;
    END IF;

    INSERT INTO visit (log_id, created_at, patient_id, doctor_id, has_assessment)
    VALUES (NEW.log_id, NEW.created_at, p_id, d_id, COALESCE(jsonb_typeof(assessment) = 'object', false));

    INSERT INTO symptom (symptom_name)
    SELECT DISTINCT value #>> '{}' FROM jsonb_array_elements(symptoms)
    ORDER BY 1 ON CONFLICT (symptom_name) DO NOTHING;
    INSERT INTO visit_symptom (log_id, position, symptom_id)
    SELECT NEW.log_id, a.pos::integer, s.symptom_id
    FROM jsonb_array_elements(symptoms) WITH ORDINALITY a(value, pos)
    JOIN symptom s ON s.symptom_name = (a.value #>> '{}');

    INSERT INTO medication (medication_name)
    SELECT DISTINCT value ->> 'medication' FROM jsonb_array_elements(prescriptions)
    ORDER BY 1 ON CONFLICT (medication_name) DO NOTHING;
    INSERT INTO prescription (log_id, position, medication_id, dosage, refills)
    SELECT NEW.log_id, a.pos::integer, m.medication_id,
           a.value ->> 'dosage', (a.value ->> 'refills')::integer
    FROM jsonb_array_elements(prescriptions) WITH ORDINALITY a(value, pos)
    JOIN medication m ON m.medication_name = (a.value ->> 'medication');
    RETURN NEW;
END;
$$;

CREATE TRIGGER visit_logs_insert
INSTEAD OF INSERT ON public.visit_logs
FOR EACH ROW EXECUTE FUNCTION healthsync.shred_visit();

-- Backfill through the same path used by the unchanged application.
INSERT INTO public.visit_logs (log_id, created_at, payload)
SELECT log_id, created_at, payload FROM public.visit_logs_raw;

CREATE INDEX visit_q3_idx ON visit (created_at, log_id) INCLUDE (doctor_id);
CREATE INDEX visit_symptom_lookup_idx ON visit_symptom (symptom_id, log_id);
CREATE INDEX prescription_lookup_idx ON prescription (medication_id, log_id);

ANALYZE patient;
ANALYZE doctor;
ANALYZE symptom;
ANALYZE medication;
ANALYZE visit;
ANALYZE visit_symptom;
ANALYZE prescription;
COMMIT;
