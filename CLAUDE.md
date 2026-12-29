# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

**SLA Recovery Audit System** - Universal system for parsing SLA documents, generating SQL queries, executing analysis, and creating official proof reports with approval workflows.

- **Frontend**: Streamlit (Python-based web UI on port 8501)
- **Backend**: FastAPI (REST API on port 8000)
- **Database**: SQLite (local dev) / PostgreSQL (production)
- **LLM**: OpenRouter API (ChatGPT/Claude)
- **SQL Engine**: DuckDB (in-process OLAP for validation and execution)
- **Orchestration**: Docker Compose (single-command startup)

## Architecture & Data Flow

```
User Upload (SLA Doc + CSV)
    ↓
LLM Parser (extracts rules, violations, SQL query)
    ↓
Math Engine (validates SQL, executes on actual data)
    ↓
Dashboard (displays violations, penalties, SLA rules)
    ↓
Approval Queue (admin reviews, approve/reject/hold)
    ↓
Proof Report (official signed report with all details)
```

### Key Components

**Backend Services** (`backend/services/`):
- `llm_service.py` - Manages LLM calls via OpenRouter (ChatGPT/Claude)
- `document_parser.py` - Parses SLA documents, extracts terms, generates SQL
- `csv_utils.py` - CSV schema extraction, intelligent type detection (numeric, date, string, boolean)
- `math_engine.py` - DuckDB SQL validation/execution, type conversion, statistics generation

**Frontend** (`frontend/app.py`):
- Multi-page Streamlit app with session state management
- 6 pages: Upload → Validation → Dashboard → Approval Queue → Proof Report (+ auth)

**Models** (`backend/models.py`):
- `User` - Authentication
- `Document` - Uploaded SLA documents
- `Query` - Generated SQL queries with extracted terms (SLA rules, etc.)
- `Calculation` - Query results, statistics, violations, approval status
- `Approval` - HITL approval workflow

**Routers** (`backend/routers/`):
- `documents.py` - Upload, parse with LLM
- `calculations.py` - Validate SQL, execute, store results
- `auth.py` - Login

## Development Workflow

### Quick Start

**Option 1: Docker (Recommended)**
```bash
./start.sh              # Linux/Mac
start.bat              # Windows
# Accesses: Frontend http://localhost:8501, Backend http://localhost:8000/docs
```

**Option 2: Local Development**
```bash
# Terminal 1: Backend
python -m uvicorn backend.main:app --reload

# Terminal 2: Frontend
cd frontend && streamlit run app.py
```

### Configuration

Create `.env` file (copy from `.env.example`):
```
LLM_PROVIDER=openrouter
OPENROUTER_API_KEY=<your_key>
LLM_MODEL=openai/gpt-4-turbo
DATABASE_URL=sqlite:///./sla_recovery.db
```

### Common Tasks

**Run Backend Only**
```bash
python -m uvicorn backend.main:app --reload
```

**Run Frontend Only**
```bash
cd frontend && streamlit run app.py
```

**Reset Database**
```bash
rm sla_recovery.db
# Restart backend (SQLAlchemy auto-creates schema)
```

**View Docker Logs**
```bash
docker-compose logs -f backend
docker-compose logs -f frontend
```

**Rebuild Docker Images**
```bash
docker-compose build --no-cache
docker-compose up
```

**Stop All Services**
```bash
docker-compose down
```

## Key Design Decisions

### Universal Data Type Handling
System detects column types automatically (numeric, date, string, boolean) instead of assuming billing data structure. This allows processing ANY CSV with ANY SLA rules, not just billing scenarios.

### CSV Schema in LLM Prompt
CSV column information (names, types, sample values) is explicitly included in LLM prompts. LLM is instructed: "ONLY use these columns, DO NOT make up column names." This prevents LLM from generating SQL with non-existent columns.

### Boolean Type Detection
Special handling for boolean columns:
- Detection: Values like 'true', 'false', '1', '0' are mapped to Python booleans
- SQL generation: LLM instructed to use `WHERE column = TRUE` (not `'True'` as string)
- Validation: Column validator checks SQL only references available columns

### Approval Workflow (3-Phase)
1. **Dashboard** - View violations & penalties (informational)
2. **Approval Queue** - Admin decides: Approve/Reject/Hold (decision point)
3. **Proof Report** - Official signed document (output, read-only)

### JSON Serialization
Response objects are serialized via `_serialize_for_json()` to handle numpy types, pandas types, datetime objects that aren't JSON-serializable by default.

## Frontend Pages

`frontend/app.py` implements multi-page flow:

- **Upload & Parse** - File upload, LLM parsing with spinner/timeout
- **Query & Validation** - Display generated SQL, validate syntax/columns
- **Dashboard** - Results summary, SLA rules, statistics, penalties
- **Approval Queue** - Review calculation, approve/reject/hold with comments
- **Proof Viewer** - Official report (violations, penalties, approver signature)
- **Login** - Auth (hardcoded: admin/admin123)

## Database Schema Evolution

Key fields in `Calculation` model support universal data types:
- `result_rows_count` - Number of rows (not `result_rows`)
- `result_columns`, `result_column_types` - Column metadata
- `sla_rules` - Extracted SLA rules from document
- `summary_statistics` - Type-specific stats (numeric, date, string)
- `sanity_check_details` - Data quality warnings

If database schema errors occur (e.g., missing columns), delete `sla_recovery.db` and restart backend.

## LLM Integration

**Provider**: OpenRouter (compatible with OpenAI SDK)
**Models**: `openai/gpt-4-turbo` (configured), supports Claude via `anthropic/claude-3-*`

**Key Prompts** (`backend/prompts.py`):
- `sla_recovery_agent` - System prompt for SLA extraction, SQL generation, rule identification
- Emphasizes: ONLY use available columns, NO made-up column names, correct SQL syntax for each data type

**LLM Response Handling**:
- Expects JSON with keys: `sla_rules`, `violation_conditions`, `sql_query`, `data_fields_required`
- Errors returned as error objects (no mock data fallback)
- Validates that generated SQL uses only available CSV columns

## Testing & Validation

**Column Validation** (`csv_utils.py`):
- `_validate_sql_columns()` - Checks SQL references only available columns
- If invalid columns found, warning added to response with suggestions

**Type Conversion** (`math_engine.py`):
- `_detect_and_convert_types()` - Converts object columns to numeric, datetime, or boolean
- Boolean detection: Maps 'true'/'false'/'1'/'0' etc. to Python bool

**SQL Validation** (`math_engine.py`):
- `validate_sql()` - Syntax check via DuckDB EXPLAIN
- `_sanity_check()` - Type-aware validation (numeric ranges, date bounds, string uniqueness)
- `_generate_statistics()` - Type-specific aggregations

## Important Files & Patterns

**Critical Paths for Common Issues**:
- Column not found error → Check `csv_utils.py` format_csv_schema_for_prompt() (explicit column list)
- Type mismatch in SQL → Check `math_engine.py` _detect_and_convert_types()
- LLM timeout → Check `frontend/app.py` api_call() timeout (120s for LLM ops)
- Boolean comparison wrong → Check `prompts.py` sla_recovery_agent system prompt

**Extending for New SLA Types**:
1. Add sample CSV to `uploads/samples/`
2. System auto-detects column types (no code changes needed)
3. LLM generates SQL with auto-detected types
4. Math Engine validates and executes (universal)

## Deployment

**Docker Setup** (see `DOCKER.md` for full guide):
- `Dockerfile.backend` - FastAPI container
- `Dockerfile.frontend` - Streamlit container
- `docker-compose.yml` - Orchestration
- `.dockerignore` - Excludes unnecessary files

**Production Readiness**:
- Environment variables via `.env` (not hardcoded)
- Database backups (delete old db, restart to recreate)
- Monitoring via `docker-compose ps`, `docker-compose logs`
- Scaling: Can add PostgreSQL, Redis, multiple replicas (see docker-compose comments)

## Quick Reference: When to Check Where

| Issue | Check |
|-------|-------|
| LLM generating wrong SQL | `prompts.py`, `csv_utils.py` (schema prompt) |
| Column validation errors | `document_parser.py` _validate_sql_columns() |
| Type conversion issues | `math_engine.py` _detect_and_convert_types() |
| Frontend timeout | `frontend/app.py` api_call() timeout setting |
| Database schema mismatch | `models.py`, reset via `rm sla_recovery.db` |
| Approval flow stuck | Check `frontend/app.py` approvals_page() logic |
| Stats calculation wrong | `math_engine.py` _generate_statistics() |
| Boolean handling broken | Check boolean detection in `csv_utils.py` and SQL in prompts |

## Git & Version Control

- `.gitignore` configured to ignore user uploads but track sample documents (`uploads/samples/`)
- `.dockerignore` excludes dev files from Docker build
- Line ending config: `git config --global core.autocrlf true` (Windows)
- All markdown docs cleaned up; single `README.md` + `DOCKER.md` + this file

## Useful Commands Summary

```bash
# Development
docker-compose up              # Start all services
./start.sh / start.bat         # Automated startup with checks

# Debugging
docker-compose logs -f         # Stream all logs
docker-compose exec backend /bin/bash  # Shell access
docker-compose ps              # Service status

# Cleanup
docker-compose down -v         # Stop and remove volumes
rm sla_recovery.db             # Reset database

# Testing locally (without Docker)
python -m uvicorn backend.main:app --reload
cd frontend && streamlit run app.py
```
