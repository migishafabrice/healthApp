-- ==============================================================================
-- DiaCare PostgreSQL Database Schema for Neon Cloud Database
-- Target Schema: diacaredb
-- Total Tables: 11 (Profiles, Blood Pressure, Blood Sugar, Food Intake, 
--               Physical Activity, Medication Prescriptions, Medication Intake, 
--               Body Measurements, Symptoms, Auth Sessions, Password Reset Codes)
-- ==============================================================================

-- Suppress duplicate notice messages during execution
SET client_min_messages = WARNING;

-- Create Schema diacaredb if it does not exist
CREATE SCHEMA IF NOT EXISTS diacaredb;

-- Explicitly set search_path to diacaredb
SET search_path TO diacaredb;

-- Enable required extensions inside diacaredb
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- Drop deprecated appointments table if it exists
DROP TABLE IF EXISTS diacaredb.appointments CASCADE;

-- ==============================================================================
-- 1. USER PROFILES
-- ==============================================================================
CREATE TABLE IF NOT EXISTS diacaredb.profiles (
    id BIGSERIAL PRIMARY KEY,
    user_uuid UUID DEFAULT gen_random_uuid() UNIQUE NOT NULL,
    username VARCHAR(255) UNIQUE NOT NULL,
    nickname VARCHAR(255),
    password VARCHAR(255) NOT NULL,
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
    local_id INT,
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
CREATE INDEX IF NOT EXISTS idx_bloodpressure_user_date ON diacaredb.bloodpressure(user_id, date_taken_on DESC) WHERE deleted_at IS NULL;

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
CREATE INDEX IF NOT EXISTS idx_bloodsugar_user_date ON diacaredb.bloodsugar(user_id, date_taken_on DESC) WHERE deleted_at IS NULL;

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
    portion_size VARCHAR(50),
    intake_date DATE NOT NULL,
    intake_time TIME,
    note TEXT,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    deleted_at TIMESTAMPTZ DEFAULT NULL
);

-- Ensure portion_size column exists if table was created previously
ALTER TABLE diacaredb.food_intake ADD COLUMN IF NOT EXISTS portion_size VARCHAR(50);

CREATE INDEX IF NOT EXISTS idx_food_intake_user_id ON diacaredb.food_intake(user_id);
CREATE INDEX IF NOT EXISTS idx_food_intake_user_updated ON diacaredb.food_intake(user_id, updated_at);
CREATE INDEX IF NOT EXISTS idx_food_intake_user_local ON diacaredb.food_intake(user_id, local_id);
CREATE INDEX IF NOT EXISTS idx_food_intake_user_date ON diacaredb.food_intake(user_id, intake_date DESC) WHERE deleted_at IS NULL;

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
    exercise_date DATE NOT NULL,
    exercise_time TIME NOT NULL,
    calories_burned INT,
    note TEXT,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    deleted_at TIMESTAMPTZ DEFAULT NULL
);

CREATE INDEX IF NOT EXISTS idx_physical_activity_user_id ON diacaredb.physical_activity(user_id);
CREATE INDEX IF NOT EXISTS idx_physical_activity_user_updated ON diacaredb.physical_activity(user_id, updated_at);
CREATE INDEX IF NOT EXISTS idx_physical_activity_user_local ON diacaredb.physical_activity(user_id, local_id);
CREATE INDEX IF NOT EXISTS idx_physical_activity_user_date ON diacaredb.physical_activity(user_id, exercise_date DESC) WHERE deleted_at IS NULL;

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
CREATE INDEX IF NOT EXISTS idx_medication_prescriptions_user_active ON diacaredb.medication_prescriptions(user_id, active) WHERE deleted_at IS NULL;

-- ==============================================================================
-- 7. MEDICATION INTAKE LOGS
-- ==============================================================================
CREATE TABLE IF NOT EXISTS diacaredb.medication_intake (
    id BIGSERIAL PRIMARY KEY,
    intake_uuid UUID DEFAULT gen_random_uuid() UNIQUE NOT NULL,
    local_id INT,
    user_id BIGINT NOT NULL REFERENCES diacaredb.profiles(id) ON DELETE CASCADE,
    medication_id BIGINT REFERENCES diacaredb.medication_prescriptions(id) ON DELETE SET NULL,
    local_medication_id INT,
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
CREATE INDEX IF NOT EXISTS idx_medication_intake_user_date ON diacaredb.medication_intake(user_id, intake_date DESC) WHERE deleted_at IS NULL;

-- ==============================================================================
-- 8. BODY MEASUREMENTS (Height, Weight, BMI)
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
CREATE INDEX IF NOT EXISTS idx_body_measurements_user_date ON diacaredb.body_measurements(user_id, measurement_date DESC) WHERE deleted_at IS NULL;

-- ==============================================================================
-- 9. SYMPTOMS LOGS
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
CREATE INDEX IF NOT EXISTS idx_symptoms_user_date ON diacaredb.symptoms(user_id, recorded_date DESC) WHERE deleted_at IS NULL;

-- ==============================================================================
-- 10. LOGIN SESSIONS & PASSWORD RESET CODES
-- ==============================================================================
CREATE TABLE IF NOT EXISTS diacaredb.auth_sessions (
    id VARCHAR(36) PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES diacaredb.profiles(id) ON DELETE CASCADE,
    refresh_jti VARCHAR(36) NOT NULL,
    previous_jti VARCHAR(36),
    rotated_at TIMESTAMPTZ,
    expires_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_diacaredb_auth_sessions_user_id ON diacaredb.auth_sessions(user_id);

CREATE TABLE IF NOT EXISTS diacaredb.password_reset_codes (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES diacaredb.profiles(id) ON DELETE CASCADE,
    code_hash VARCHAR(64) NOT NULL,
    attempts INT DEFAULT 0 NOT NULL,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_diacaredb_password_reset_codes_user_id ON diacaredb.password_reset_codes(user_id);

-- Reset client min messages level
RESET client_min_messages;

-- ==============================================================================
-- AUTOMATIC UPDATED_AT TRIGGER FUNCTION
-- ==============================================================================
CREATE OR REPLACE FUNCTION diacaredb.update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ language 'plpgsql';

-- Attach update_updated_at_column trigger to the 9 tables that have updated_at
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
            'body_measurements', 'symptoms'
          )
    LOOP
        EXECUTE format('DROP TRIGGER IF EXISTS trg_update_%I_updated_at ON diacaredb.%I;', t, t);
        EXECUTE format('CREATE TRIGGER trg_update_%I_updated_at BEFORE UPDATE ON diacaredb.%I FOR EACH ROW EXECUTE FUNCTION diacaredb.update_updated_at_column();', t, t);
    END LOOP;
END;
$$;

-- ==============================================================================
-- VERIFICATION QUERY: Confirm all 11 tables exist in diacaredb schema
-- ==============================================================================
SELECT table_schema, table_name 
FROM information_schema.tables 
WHERE table_schema = 'diacaredb' 
ORDER BY table_name;
