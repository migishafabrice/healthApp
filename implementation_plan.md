# Implementation Plan - Health App Backend Migration (FastAPI, PostgreSQL & Gemini AI)

This plan outlines the architecture and step-by-step implementation for creating **`health-backend`**, a high-performance Python FastAPI service. The backend will take over PostgreSQL database management (`diacaredb` schema) and Gemini AI recommendations from the **`health-mob-app`** Flutter project.

> [!NOTE]
> As requested, we will **first build and test the complete backend**. Once the backend is fully functional, verified, and operational, a follow-up phase will transition `health-mob-app` to consume the new backend APIs and remove direct PostgreSQL (`package:postgres`) and Gemini SDK connections from the Flutter app.

---

## Technical Architecture & Design

### 1. Technology Stack
- **Framework**: FastAPI (Python 3.13)
- **ASGI Server**: Uvicorn
- **Database & ORM**: PostgreSQL (`neondb` / schema `diacaredb`), SQLAlchemy 2.0 (Async) + `asyncpg` / `psycopg`
- **Data Validation & Settings**: Pydantic v2 & `pydantic-settings`
- **Authentication**: JWT (JSON Web Tokens) via `python-jose` / `PyJWT` & password hashing (`pwdlib` / `passlib` with `bcrypt`)
- **AI Integration**: Google Generative AI SDK (`google-genai` / `google-generativeai`) targeting model `gemini-3.6-flash` (with fallbacks to `gemini-2.5-pro`, `gemini-3.5-flash`)

### 2. Directory Structure (`health-backend`)
```
health-backend/
├── app/
│   ├── api/
│   │   ├── deps.py                 # Dependency injections (DB sessions, current user auth)
│   │   └── v1/
│   │       ├── ai.py               # AI recommendation routes
│   │       ├── auth.py             # User registration & JWT login routes
│   │       ├── health.py           # Individual CRUD endpoints for health metrics
│   │       ├── sync.py             # Offline-first batch data sync route
│   │       └── router.py           # Combined API v1 Router
│   ├── core/
│   │   ├── config.py               # App configuration & env variables loading
│   │   ├── db.py                   # Async SQLAlchemy engine & session maker
│   │   └── security.py             # Password hashing & JWT generation/verification
│   ├── models/
│   │   └── models.py               # SQLAlchemy ORM models matching postgres_schema.sql (diacaredb schema)
│   ├── schemas/
│   │   ├── ai.py                   # Pydantic models for Gemini request & structured response
│   │   ├── auth.py                 # Pydantic models for register/login/user profile
│   │   └── health.py               # Pydantic models for all 10 health record types & batch sync
│   ├── services/
│   │   ├── ai_service.py           # Gemini AI prompt engine & analysis service
│   │   └── sync_service.py         # Batch synchronization & data aggregation engine
│   └── main.py                     # FastAPI application factory & middleware setup
├── postgres_schema.sql             # Target database schema DDL script
├── requirements.txt                # Python dependencies specification
├── .env.example                    # Sample environment variables
├── .env                            # Active environment configuration
└── README.md                       # Documentation & execution instructions
```

---

## User Review Required

> [!IMPORTANT]
> 1. **Database Schema**: The backend will target the PostgreSQL database schema `diacaredb` containing the 10 tables defined in `postgres_schema.sql`: `profiles`, `bloodpressure`, `bloodsugar`, `food_intake`, `physical_activity`, `medication_prescriptions`, `medication_intake`, `appointments`, `body_measurements`, and `symptoms`.
> 2. **Environment Variables**: The backend will load database credentials (`DB_HOST`, `DB_NAME`, `DB_USERNAME`, `DB_PASSWORD`, `DB_PORT`, `DB_SCHEMA`) and AI keys (`GEMINI_API_KEY`, `GEMINI_MODEL`) from `.env`.

---

## Proposed Changes

### Phase 1: Backend Setup & Core Infrastructure (`health-backend`)

#### [NEW] [requirements.txt](file:///d:/Projects%20-%20App/HealthApp/health-backend/requirements.txt)
Define project dependencies: `fastapi`, `uvicorn[standard]`, `sqlalchemy`, `asyncpg`, `psycopg2-binary`, `pydantic`, `pydantic-settings`, `python-dotenv`, `python-jose[cryptography]`, `passlib[bcrypt]`, `google-generativeai` / `google-genai`.

#### [NEW] [.env.example](file:///d:/Projects%20-%20App/HealthApp/health-backend/.env.example) & [.env](file:///d:/Projects%20-%20App/HealthApp/health-backend/.env)
Provide environment configuration for Database connection parameters, JWT secret keys, and Gemini AI credentials.

#### [NEW] [app/core/config.py](file:///d:/Projects%20-%20App/HealthApp/health-backend/app/core/config.py)
`Pydantic BaseSettings` class for loading environment variables safely.

#### [NEW] [app/core/db.py](file:///d:/Projects%20-%20App/HealthApp/health-backend/app/core/db.py)
Async SQLAlchemy engine initialization, `AsyncSession` dependency, and automatic schema initialization helper.

#### [NEW] [app/core/security.py](file:///d:/Projects%20-%20App/HealthApp/health-backend/app/core/security.py)
Password hashing utilities (using bcrypt/passlib) and JWT token generation & verification utilities.

---

### Phase 2: Database Models & Schemas (`health-backend`)

#### [NEW] [app/models/models.py](file:///d:/Projects%20-%20App/HealthApp/health-backend/app/models/models.py)
SQLAlchemy ORM models mapped to `diacaredb` schema tables:
- `Profile` (`profiles`)
- `BloodPressure` (`bloodpressure`)
- `BloodSugar` (`bloodsugar`)
- `FoodIntake` (`food_intake`)
- `PhysicalActivity` (`physical_activity`)
- `MedicationPrescription` (`medication_prescriptions`)
- `MedicationIntake` (`medication_intake`)
- `Appointment` (`appointments`)
- `BodyMeasurement` (`body_measurements`)
- `Symptom` (`symptoms`)

#### [NEW] [app/schemas/auth.py](file:///d:/Projects%20-%20App/HealthApp/health-backend/app/schemas/auth.py)
Pydantic schemas for `UserRegister`, `UserLogin`, `Token`, `ProfileResponse`.

#### [NEW] [app/schemas/health.py](file:///d:/Projects%20-%20App/HealthApp/health-backend/app/schemas/health.py)
Pydantic schemas for health metrics CRUD operations and offline-first batch sync requests (`SyncPayload`, `SyncResponse`).

#### [NEW] [app/schemas/ai.py](file:///d:/Projects%20-%20App/HealthApp/health-backend/app/schemas/ai.py)
Pydantic schemas for AI analysis requests (`AiAnalysisRequest`) and structured responses (`AiAnalysisResult`, `Confidence`, `SelfManagement`, `SymptomAnalysis`, `CategorizedHealthInsights`).

---

### Phase 3: Services & Endpoints (`health-backend`)

#### [NEW] [app/services/ai_service.py](file:///d:/Projects%20-%20App/HealthApp/health-backend/app/services/ai_service.py)
Port the Type 2 Diabetes AI analysis engine from Dart to Python:
- Gemini model resolution (`gemini-3.6-flash`, with fallbacks).
- Structured prompt formatting matching the exact JSON schema.
- Resilient fallback handling & JSON parsing.

#### [NEW] [app/services/sync_service.py](file:///d:/Projects%20-%20App/HealthApp/health-backend/app/services/sync_service.py)
Batch data sync engine to handle upserts of mobile records into PostgreSQL, resolving local IDs with cloud IDs.

#### [NEW] [app/api/deps.py](file:///d:/Projects%20-%20App/HealthApp/health-backend/app/api/deps.py)
FastAPI dependency functions for obtaining DB session `get_db` and authenticating current user `get_current_user`.

#### [NEW] [app/api/v1/auth.py](file:///d:/Projects%20-%20App/HealthApp/health-backend/app/api/v1/auth.py)
Endpoints:
- `POST /auth/register`
- `POST /auth/login`
- `GET /auth/me`

#### [NEW] [app/api/v1/sync.py](file:///d:/Projects%20-%20App/HealthApp/health-backend/app/api/v1/sync.py)
Endpoint:
- `POST /sync` (processes offline sync payload for blood pressure, blood sugar, food, exercise, medications, symptoms, measurements, appointments).

#### [NEW] [app/api/v1/health.py](file:///d:/Projects%20-%20App/HealthApp/health-backend/app/api/v1/health.py)
RESTful CRUD endpoints for health metrics.

#### [NEW] [app/api/v1/ai.py](file:///d:/Projects%20-%20App/HealthApp/health-backend/app/api/v1/ai.py)
Endpoints:
- `POST /ai/recommendations`: Accepts health request or aggregates records from DB for the specified user and generates Gemini AI analysis.

#### [NEW] [app/main.py](file:///d:/Projects%20-%20App/HealthApp/health-backend/app/main.py)
Main FastAPI application entry point, registering routes, CORS middleware, exception handlers, and startup database schema verification.

---

### Phase 4: Migration Plan for `health-mob-app` (Subsequent Step)

*Note: This phase will be executed after backend construction is verified.*
1. Update `ApiService` and `SyncService` in Flutter to communicate exclusively with `health-backend` endpoints (`/auth/login`, `/sync`, `/ai/recommendations`).
2. Remove `postgres` package dependency from `pubspec.yaml`.
3. Remove direct postgres connection `DatabaseService` and direct `GeminiAiAnalysisService` calls from Flutter.

---

## Verification Plan

### Automated Tests
1. **Virtual Environment & Dependencies**: Create python venv in `health-backend` and install dependencies.
2. **Database & API Sanity Check**: Run FastAPI application using `uvicorn app.main:app --host 0.0.0.0 --port 8000`.
3. **Endpoint Tests**:
   - Verify OpenAPI docs endpoint at `http://localhost:8000/docs`.
   - Test `/auth/register` and `/auth/login`.
   - Test `/sync` batch endpoint.
   - Test `/ai/recommendations` endpoint against Gemini API.

### Manual Verification
1. Inspect OpenAPI interactive UI (`/docs`).
2. Run test queries to verify database records are correctly created under the `diacaredb` schema in PostgreSQL.
