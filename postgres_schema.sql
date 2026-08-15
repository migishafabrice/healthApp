-- ==============================================================================
-- ONLINE POSTGRESQL DATABASE SCHEMA FOR HEALTH APP (DIACARE)
-- Target Database: neondb
-- Target Schema: diacaredb
-- ==============================================================================

-- 1. Create schema explicitly
CREATE SCHEMA IF NOT EXISTS diacaredb;

-- 2. Enable UUID extension in diacaredb schema (Optional: gen_random_uuid() is built-in for Postgres 13+)
CREATE EXTENSION IF NOT EXISTS "uuid-ossp" WITH SCHEMA diacaredb;

-- ==============================================================================
-- 1. PROFILES (USERS & TENANTS)
-- ==============================================================================
CREATE TABLE IF NOT EXISTS diacaredb.profiles (
    id BIGSERIAL PRIMARY KEY,
    user_uuid UUID DEFAULT gen_random_uuid() UNIQUE NOT NULL,
    username VARCHAR(255) NOT NULL UNIQUE,
    nickname VARCHAR(255),
    password VARCHAR(255) NOT NULL, -- Hashed password
    function VARCHAR(100),
    address TEXT,
    dob DATE,
    sex VARCHAR(20),
    first_diagnosis_date DATE,
    smoking_status VARCHAR(50),
    alcohol_consumption VARCHAR(50),
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    deleted_at TIMESTAMPTZ DEFAULT NULL
);

CREATE INDEX IF NOT EXISTS idx_profiles_username ON diacaredb.profiles(username);
CREATE INDEX IF NOT EXISTS idx_profiles_user_uuid ON diacaredb.profiles(user_uuid);

-- ==============================================================================
-- 2. BLOOD PRESSURE RECORDS
-- ==============================================================================
CREATE TABLE IF NOT EXISTS diacaredb.bloodpressure (
    id BIGSERIAL PRIMARY KEY,
    record_uuid UUID DEFAULT gen_random_uuid() UNIQUE NOT NULL,
    local_id INT, -- SQLite ID on the user's mobile device
    user_id BIGINT NOT NULL REFERENCES diacaredb.profiles(id) ON DELETE CASCADE,
    systolic INT NOT NULL,
    diastolic INT NOT NULL,
    pulse INT,
    note TEXT,
    date_taken_on DATE,
    time_taken_on TIME,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    deleted_at TIMESTAMPTZ DEFAULT NULL
);

CREATE INDEX IF NOT EXISTS idx_bloodpressure_user_id ON diacaredb.bloodpressure(user_id);
CREATE INDEX IF NOT EXISTS idx_bloodpressure_user_updated ON diacaredb.bloodpressure(user_id, updated_at);
CREATE INDEX IF NOT EXISTS idx_bloodpressure_user_local ON diacaredb.bloodpressure(user_id, local_id);

-- ==============================================================================
-- 3. BLOOD SUGAR RECORDS
-- ==============================================================================
CREATE TABLE IF NOT EXISTS diacaredb.bloodsugar (
    id BIGSERIAL PRIMARY KEY,
    record_uuid UUID DEFAULT gen_random_uuid() UNIQUE NOT NULL,
    local_id INT,
    user_id BIGINT NOT NULL REFERENCES diacaredb.profiles(id) ON DELETE CASCADE,
    type_measurement VARCHAR(100),
    meal_relation VARCHAR(100),
    level NUMERIC(6, 2) NOT NULL,
    unit VARCHAR(20),
    date_taken_on DATE,
    time_taken_on TIME,
    note TEXT,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    deleted_at TIMESTAMPTZ DEFAULT NULL
);

CREATE INDEX IF NOT EXISTS idx_bloodsugar_user_id ON diacaredb.bloodsugar(user_id);
CREATE INDEX IF NOT EXISTS idx_bloodsugar_user_updated ON diacaredb.bloodsugar(user_id, updated_at);
CREATE INDEX IF NOT EXISTS idx_bloodsugar_user_local ON diacaredb.bloodsugar(user_id, local_id);

-- ==============================================================================
-- 4. FOOD INTAKE RECORDS
-- ==============================================================================
CREATE TABLE IF NOT EXISTS diacaredb.food_intake (
    id BIGSERIAL PRIMARY KEY,
    record_uuid UUID DEFAULT gen_random_uuid() UNIQUE NOT NULL,
    local_id INT,
    user_id BIGINT NOT NULL REFERENCES diacaredb.profiles(id) ON DELETE CASCADE,
    food_description TEXT NOT NULL,
    quantity INT,
    calories INT,
    meal_type VARCHAR(50),
    intake_date DATE NOT NULL,
    intake_time TIME,
    note TEXT,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    deleted_at TIMESTAMPTZ DEFAULT NULL
);

CREATE INDEX IF NOT EXISTS idx_food_intake_user_id ON diacaredb.food_intake(user_id);
CREATE INDEX IF NOT EXISTS idx_food_intake_user_updated ON diacaredb.food_intake(user_id, updated_at);
CREATE INDEX IF NOT EXISTS idx_food_intake_user_local ON diacaredb.food_intake(user_id, local_id);

-- ==============================================================================
-- 5. PHYSICAL ACTIVITY RECORDS
-- ==============================================================================
CREATE TABLE IF NOT EXISTS diacaredb.physical_activity (
    id BIGSERIAL PRIMARY KEY,
    record_uuid UUID DEFAULT gen_random_uuid() UNIQUE NOT NULL,
    local_id INT,
    user_id BIGINT NOT NULL REFERENCES diacaredb.profiles(id) ON DELETE CASCADE,
    exercise_type VARCHAR(100) NOT NULL,
    intensity_level VARCHAR(50),
    duration_minutes INT NOT NULL,
    exercise_time TIME NOT NULL,
    calories_burned INT,
    exercise_date DATE NOT NULL,
    note TEXT,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    deleted_at TIMESTAMPTZ DEFAULT NULL
);

CREATE INDEX IF NOT EXISTS idx_physical_activity_user_id ON diacaredb.physical_activity(user_id);
CREATE INDEX IF NOT EXISTS idx_physical_activity_user_updated ON diacaredb.physical_activity(user_id, updated_at);
CREATE INDEX IF NOT EXISTS idx_physical_activity_user_local ON diacaredb.physical_activity(user_id, local_id);

-- ==============================================================================
-- 6. MEDICATION PRESCRIPTIONS
-- ==============================================================================
CREATE TABLE IF NOT EXISTS diacaredb.medication_prescriptions (
    id BIGSERIAL PRIMARY KEY,
    prescription_uuid UUID DEFAULT gen_random_uuid() UNIQUE NOT NULL,
    local_id INT,
    user_id BIGINT NOT NULL REFERENCES diacaredb.profiles(id) ON DELETE CASCADE,
    medication_name VARCHAR(255) NOT NULL,
    medication_type VARCHAR(100) NOT NULL,
    dosage VARCHAR(100) NOT NULL,
    frequency INT NOT NULL,
    note TEXT,
    active BOOLEAN DEFAULT TRUE NOT NULL,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    deleted_at TIMESTAMPTZ DEFAULT NULL
);

CREATE INDEX IF NOT EXISTS idx_medication_prescriptions_user_id ON diacaredb.medication_prescriptions(user_id);
CREATE INDEX IF NOT EXISTS idx_medication_prescriptions_user_updated ON diacaredb.medication_prescriptions(user_id, updated_at);
CREATE INDEX IF NOT EXISTS idx_medication_prescriptions_user_local ON diacaredb.medication_prescriptions(user_id, local_id);

-- ==============================================================================
-- 7. MEDICATION INTAKE LOGS
-- ==============================================================================
CREATE TABLE IF NOT EXISTS diacaredb.medication_intake (
    id BIGSERIAL PRIMARY KEY,
    intake_uuid UUID DEFAULT gen_random_uuid() UNIQUE NOT NULL,
    local_id INT,
    user_id BIGINT NOT NULL REFERENCES diacaredb.profiles(id) ON DELETE CASCADE,
    medication_id BIGINT REFERENCES diacaredb.medication_prescriptions(id) ON DELETE SET NULL,
    local_medication_id INT, -- SQLite FK reference to local medication prescription ID
    dosage_taken VARCHAR(100) NOT NULL,
    session VARCHAR(50) NOT NULL,
    intake_date DATE NOT NULL,
    intake_time TIME NOT NULL,
    note TEXT,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    deleted_at TIMESTAMPTZ DEFAULT NULL
);

CREATE INDEX IF NOT EXISTS idx_medication_intake_user_id ON diacaredb.medication_intake(user_id);
CREATE INDEX IF NOT EXISTS idx_medication_intake_user_updated ON diacaredb.medication_intake(user_id, updated_at);
CREATE INDEX IF NOT EXISTS idx_medication_intake_user_local ON diacaredb.medication_intake(user_id, local_id);

-- ==============================================================================
-- 8. APPOINTMENTS
-- ==============================================================================
CREATE TABLE IF NOT EXISTS diacaredb.appointments (
    id BIGSERIAL PRIMARY KEY,
    appointment_uuid UUID DEFAULT gen_random_uuid() UNIQUE NOT NULL,
    local_id INT,
    user_id BIGINT NOT NULL REFERENCES diacaredb.profiles(id) ON DELETE CASCADE,
    appointment_with VARCHAR(255) NOT NULL,
    appointment_type VARCHAR(100) NOT NULL,
    appointment_date TIMESTAMPTZ NOT NULL,
    appointment_status VARCHAR(50) NOT NULL,
    appointment_outcome TEXT,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    deleted_at TIMESTAMPTZ DEFAULT NULL
);

CREATE INDEX IF NOT EXISTS idx_appointments_user_id ON diacaredb.appointments(user_id);
CREATE INDEX IF NOT EXISTS idx_appointments_user_updated ON diacaredb.appointments(user_id, updated_at);
CREATE INDEX IF NOT EXISTS idx_appointments_user_local ON diacaredb.appointments(user_id, local_id);

-- ==============================================================================
-- 9. BODY MEASUREMENTS (Height, Weight, BMI)
-- ==============================================================================
CREATE TABLE IF NOT EXISTS diacaredb.body_measurements (
    id BIGSERIAL PRIMARY KEY,
    measurement_uuid UUID DEFAULT gen_random_uuid() UNIQUE NOT NULL,
    local_id INT,
    user_id BIGINT NOT NULL REFERENCES diacaredb.profiles(id) ON DELETE CASCADE,
    height_cm NUMERIC(5, 2) NOT NULL,
    weight_kg NUMERIC(5, 2) NOT NULL,
    bmi NUMERIC(4, 2) NOT NULL,
    measurement_date DATE NOT NULL,
    measurement_time TIME NOT NULL,
    note TEXT,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    deleted_at TIMESTAMPTZ DEFAULT NULL
);

CREATE INDEX IF NOT EXISTS idx_body_measurements_user_id ON diacaredb.body_measurements(user_id);
CREATE INDEX IF NOT EXISTS idx_body_measurements_user_updated ON diacaredb.body_measurements(user_id, updated_at);
CREATE INDEX IF NOT EXISTS idx_body_measurements_user_local ON diacaredb.body_measurements(user_id, local_id);

-- ==============================================================================
-- 10. SYMPTOMS
-- ==============================================================================
CREATE TABLE IF NOT EXISTS diacaredb.symptoms (
    id BIGSERIAL PRIMARY KEY,
    symptom_uuid UUID DEFAULT gen_random_uuid() UNIQUE NOT NULL,
    local_id INT,
    user_id BIGINT NOT NULL REFERENCES diacaredb.profiles(id) ON DELETE CASCADE,
    symptom_name VARCHAR(255) NOT NULL,
    severity INT,
    note TEXT,
    recorded_date DATE,
    recorded_time TIME,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    deleted_at TIMESTAMPTZ DEFAULT NULL
);

CREATE INDEX IF NOT EXISTS idx_symptoms_user_id ON diacaredb.symptoms(user_id);
CREATE INDEX IF NOT EXISTS idx_symptoms_user_updated ON diacaredb.symptoms(user_id, updated_at);
CREATE INDEX IF NOT EXISTS idx_symptoms_user_local ON diacaredb.symptoms(user_id, local_id);

-- ==============================================================================
-- AUTOMATIC TIMESTAMP TRIGGER FOR `updated_at`
-- ==============================================================================
CREATE OR REPLACE FUNCTION diacaredb.update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ language 'plpgsql';

-- Attach update_updated_at_column trigger to all tables explicitly in diacaredb
DO $$
DECLARE
    t text;
BEGIN
    FOR t IN
        SELECT table_name
        FROM information_schema.tables
        WHERE table_schema = 'diacaredb'
          AND table_type = 'BASE TABLE'
          AND table_name IN (
            'profiles', 'bloodpressure', 'bloodsugar', 'food_intake',
            'physical_activity', 'medication_prescriptions', 'medication_intake',
            'appointments', 'body_measurements', 'symptoms'
          )
    LOOP
        EXECUTE format('DROP TRIGGER IF EXISTS trg_update_%I_updated_at ON diacaredb.%I;', t, t);
        EXECUTE format('CREATE TRIGGER trg_update_%I_updated_at BEFORE UPDATE ON diacaredb.%I FOR EACH ROW EXECUTE FUNCTION diacaredb.update_updated_at_column();', t, t);
    END LOOP;
END;
$$;

-- ==============================================================================
-- VERIFICATION QUERY: Confirm all 10 tables exist in diacaredb schema
-- ==============================================================================
SELECT table_schema, table_name 
FROM information_schema.tables 
WHERE table_schema = 'diacaredb' 
ORDER BY table_name;
