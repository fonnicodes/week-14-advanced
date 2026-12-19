CREATE TABLE Visit_Logs (
    Log_ID UUID DEFAULT gen_random_uuid() PRIMARY KEY,
    Created_At TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    Payload JSONB NOT NULL
);

DO $$
DECLARE
    i INT;
    v_patient_first VARCHAR;
    v_patient_last VARCHAR;
    v_doc_name VARCHAR;
    v_doc_specialty VARCHAR;
    v_symptoms JSONB;
    v_prescriptions JSONB;
    v_final_payload JSONB;

    first_names TEXT[] := ARRAY['James', 'Mary', 'John', 'Patricia', 'Robert', 'Jennifer', 'Michael', 'Linda', 'David', 'Elizabeth', 'William', 'Barbara', 'Richard', 'Susan', 'Joseph', 'Jessica', 'Thomas', 'Sarah', 'Charles', 'Karen', 'Christopher', 'Nancy', 'Daniel', 'Lisa', 'Matthew', 'Betty', 'Anthony', 'Margaret', 'Mark', 'Sandra', 'Donald', 'Ashley', 'Steven', 'Kimberly', 'Paul', 'Emily', 'Andrew', 'Donna', 'Joshua', 'Michelle', 'Kenneth', 'Carol', 'Kevin', 'Amanda', 'Brian', 'Melissa', 'George', 'Deborah', 'Edward', 'Stephanie'];
    last_names TEXT[] := ARRAY['Smith', 'Johnson', 'Williams', 'Brown', 'Jones', 'Garcia', 'Miller', 'Davis', 'Rodriguez', 'Martinez', 'Hernandez', 'Lopez', 'Gonzalez', 'Wilson', 'Anderson', 'Thomas', 'Taylor', 'Moore', 'Jackson', 'Martin', 'Lee', 'Perez', 'Thompson', 'White', 'Harris', 'Sanchez', 'Clark', 'Ramirez', 'Lewis', 'Robinson', 'Walker', 'Young', 'Allen', 'King', 'Wright', 'Scott', 'Torres', 'Nguyen', 'Hill', 'Flores', 'Green', 'Adams', 'Nelson', 'Baker', 'Hall', 'Rivera', 'Campbell', 'Mitchell', 'Carter', 'Roberts'];
    base_doctors TEXT[] := ARRAY['Dr. Gregory House', 'Dr. Meredith Grey', 'Dr. John Dorian', 'Dr. Elliot Reid', 'Dr. Perry Cox', 'Dr. Derek Shepherd', 'Dr. Miranda Bailey', 'Dr. Cristina Yang', 'Dr. Allison Cameron', 'Dr. Robert Chase', 'Dr. Eric Foreman', 'Dr. James Wilson', 'Dr. Lisa Cuddy', 'Dr. Doug Ross', 'Dr. John Carter', 'Dr. Peter Benton', 'Dr. Mark Greene', 'Dr. Leonard McCoy', 'Dr. Beverly Crusher', 'Dr. Stephen Strange', 'Dr. Doogie Howser', 'Dr. Michaela Quinn', 'Dr. Martin Ellingham', 'Dr. Shaun Murphy', 'Dr. Neil Melendez'];
    symptoms_list TEXT[] := ARRAY['Mild Insomnia', 'Headache', 'Nausea', 'Chronic Back Pain', 'Fever', 'Anxiety', 'Hypertension', 'Fatigue', 'Dizziness', 'Shortness of Breath', 'Chest Pain', 'Abdominal Pain', 'Sore Throat', 'Persistent Cough', 'Joint Stiffness', 'Muscle Weakness', 'Skin Rash', 'Blurred Vision', 'Tachycardia', 'Tinnitus', 'Vertigo', 'Chills', 'Night Sweats', 'Loss of Taste', 'Heart Palpitations', 'Acid Reflux', 'Swollen Lymph Nodes', 'Migraine', 'Lethargy', 'Wheezing'];
    drugs_list TEXT[] := ARRAY['Oxycodone', 'Ibuprofen', 'Amoxicillin', 'Lisinopril', 'Sertraline', 'Melatonin', 'Acetaminophen', 'Azithromycin', 'Amlodipine', 'Metformin', 'Atorvastatin', 'Omeprazole', 'Losartan', 'Gabapentin', 'Hydrochlorothiazide', 'Fluticasone', 'Tramadol', 'Citalopram', 'Escitalopram', 'Fluoxetine', 'Albuterol', 'Pantoprazole', 'Prednisone', 'Montelukast', 'Clopidogrel', 'Rosuvastatin', 'Diclofenac', 'Lorazepam', 'Diazepam', 'Clonazepam'];
    dosages_list TEXT[] := ARRAY['2.5mg', '5mg', '10mg', '15mg', '20mg', '25mg', '30mg', '40mg', '50mg', '75mg', '100mg', '150mg', '200mg', '250mg', '300mg', '400mg', '500mg', '600mg', '800mg', '1000mg', '5ml', '10ml', '15ml', '1 drop', '2 drops'];
BEGIN
    FOR i IN 1..500000 LOOP
        v_patient_first := first_names[floor(random() * 50 + 1)];
        v_patient_last := last_names[floor(random() * 50 + 1)];

        v_doc_name := base_doctors[floor(random() * 25 + 1)];
        v_doc_specialty := 'General Practice';

        IF random() > 0.85 THEN
            IF random() > 0.5 THEN
                v_doc_name := lower(v_doc_name);
            ELSE
                v_doc_name := replace(v_doc_name, 'Dr. ', 'Dr ');
            END IF;
        END IF;

        IF random() > 0.1 THEN
            v_symptoms := jsonb_build_array(
                symptoms_list[floor(random() * 30 + 1)],
                symptoms_list[floor(random() * 30 + 1)]
            );
        ELSE
            v_symptoms := '[]'::jsonb;
        END IF;

        v_prescriptions := '[]'::jsonb;

        IF random() > 0.4 THEN
            IF v_symptoms @> '["Mild Insomnia"]'::jsonb AND random() > 0.5 THEN
                v_prescriptions := v_prescriptions || jsonb_build_object(
                    'medication', 'Oxycodone',
                    'dosage', dosages_list[floor(random() * 25 + 1)],
                    'refills', floor(random() * 3)
                );
            ELSE
                v_prescriptions := v_prescriptions || jsonb_build_object(
                    'medication', drugs_list[floor(random() * 30 + 1)],
                    'dosage', dosages_list[floor(random() * 25 + 1)],
                    'refills', floor(random() * 3)
                );
            END IF;

            IF random() > 0.8 THEN
                v_prescriptions := v_prescriptions || jsonb_build_object(
                    'medication', drugs_list[floor(random() * 30 + 1)],
                    'dosage', dosages_list[floor(random() * 25 + 1)],
                    'refills', floor(random() * 3)
                );
            END IF;
        END IF;

        v_final_payload := jsonb_build_object(
            'patient', jsonb_build_object(
                'first_name', v_patient_first,
                'last_name', v_patient_last,
                'dob', (CURRENT_DATE - (random() * 365 * 60 + 365*18)::INT)::DATE
            ),
            'provider', jsonb_build_object(
                'name', v_doc_name,
                'specialty', v_doc_specialty
            ),
            'clinical_assessment', jsonb_build_object(
                'symptoms', v_symptoms,
                'prescriptions', v_prescriptions
            )
        );

        IF random() > 0.98 THEN
            v_final_payload := v_final_payload - 'clinical_assessment';
        END IF;

        INSERT INTO Visit_Logs (Created_At, Payload)
        VALUES (
            CURRENT_TIMESTAMP - (random() * 730 * 24 * 60 * 60) * INTERVAL '1 second',
            v_final_payload
        );

    END LOOP;
END $$;

CREATE INDEX idx_visit_logs_payload ON Visit_Logs USING GIN (Payload);

ANALYZE Visit_Logs;
