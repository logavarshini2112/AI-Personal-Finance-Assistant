# AI-Powered Personal Finance Intelligence System — Backend

FastAPI + SQLAlchemy (PyMySQL) backend foundation connected to the existing MySQL database `ai_finance_db`.

## Prerequisites

- Python **3.12** (virtual environment already configured at `../.venv`)
- Running MySQL server with the `ai_finance_db` database and existing tables:
  - `users`
  - `user_profiles`
  - `financial_profiles`
  - `categories`
  - `transactions`

## Setup & Installation

1. Activate the virtual environment from the project root (`AI-Finance-Assistant`):

   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```

2. Install backend dependencies (if setting up a fresh environment):

   ```powershell
   pip install -r backend\requirements.txt
   ```

   > **Note:** If your MySQL 8+ user authenticates with `caching_sha2_password` or `sha256_password`, also install `cryptography`:
   > ```powershell
   > pip install cryptography
   > ```

3. Configure environment variables in `backend/.env` (never commit `.env` to git):

   If `backend/.env` does not exist yet, copy `backend/.env.example`:

   ```powershell
   Copy-Item backend\.env.example backend\.env
   ```

   Update `DB_USER` and `DB_PASSWORD` in `backend/.env` with your MySQL credentials:

   ```env
   DB_HOST=127.0.0.1
   DB_PORT=3306
   DB_NAME=ai_finance_db
   DB_USER=your_actual_mysql_user
   DB_PASSWORD=your_actual_mysql_password
   CORS_ORIGINS=http://localhost:5173
   ```

## Running the Backend

From the `backend/` directory:

```powershell
cd backend
..\.venv\Scripts\uvicorn.exe app.main:app --reload --host 127.0.0.1 --port 8000
```

Or directly from the repository root (`AI-Finance-Assistant`):

```powershell
.\.venv\Scripts\uvicorn.exe app.main:app --app-dir backend --reload --host 127.0.0.1 --port 8000
```

## Available Endpoints

- **GET `/health`** — Application liveness check (does not query MySQL).
- **GET `/health/db`** — Verifies MySQL connectivity (`SELECT 1`) and uses SQLAlchemy Inspector (`inspect(engine).get_table_names()`) to verify the existing tables in `ai_finance_db` without altering schema or data.
- **User Management (`/api/v1/users`)**:
  - `POST /api/v1/users` — Create a new user (hashes password with Argon2, returns `201`).
  - `GET /api/v1/users` — List users with `skip` and `limit` pagination.
  - `GET /api/v1/users/{user_id}` — Fetch a user by ID (`404` if missing).
  - `PATCH /api/v1/users/{user_id}` — Partially update `full_name`, `email`, or `password`.
  - `DELETE /api/v1/users/{user_id}` — Delete a user by ID (`204` on success, `404` if missing, `409` if referenced by child records).
- **User Profile (`/api/v1/users/{user_id}/profile`)**:
  - `POST /api/v1/users/{user_id}/profile` — Create a 1:1 profile (`age` 13–120, `occupation` max 100 chars; `404` if user missing, `409` if profile already exists).
  - `GET /api/v1/users/{user_id}/profile` — Fetch a user's profile (`404` if user or profile missing).
  - `PATCH /api/v1/users/{user_id}/profile` — Partially update `age` and/or `occupation` (`404` if missing).
  - `DELETE /api/v1/users/{user_id}/profile` — Delete a user's profile (`204` on success, `404` if missing).
- **Financial Profile (`/api/v1/users/{user_id}/financial-profile`)**:
  - `POST /api/v1/users/{user_id}/financial-profile` — Create a 1:1 financial profile with non-negative `DECIMAL(12,2)` income and expenses, `currency` (max 10 characters, default `INR`), and optional `financial_goal` (max 255 characters).
  - `GET /api/v1/users/{user_id}/financial-profile` — Fetch a user's financial profile (`404` if user or profile is missing).
  - `PATCH /api/v1/users/{user_id}/financial-profile` — Partially update supplied financial profile fields; `financial_goal` may be cleared with `null`.
  - `DELETE /api/v1/users/{user_id}/financial-profile` — Delete a user's financial profile (`204` on success, `404` if missing).
- **Categories (`/api/v1/categories`)**:
  - `POST /api/v1/categories` — Create a category with a unique
    (`category_name`, `category_type`) pair.
  - `GET /api/v1/categories` — List categories with `skip`/`limit` pagination
    and optional `category_type` filtering.
  - `GET /api/v1/categories/{category_id}` — Fetch a category by ID.
  - `PATCH /api/v1/categories/{category_id}` — Partially update its name and/or type.
  - `DELETE /api/v1/categories/{category_id}` — Delete a category (`409` if transactions reference it).
- **Transactions (`/api/v1/transactions`)**:
  - `POST /api/v1/transactions` — Create a transaction for an existing user;
    an optional category must match its `transaction_type`.
  - `GET /api/v1/transactions` — List with user, category, type, and inclusive
    date filters plus `skip`/`limit` pagination.
  - `GET /api/v1/transactions/{transaction_id}` — Fetch a transaction by ID.
  - `PATCH /api/v1/transactions/{transaction_id}` — Partially update a transaction
    while validating the resulting user/category/type state.
  - `DELETE /api/v1/transactions/{transaction_id}` — Delete a transaction.
- **GET `/docs`** — Interactive Swagger UI (enabled when `APP_ENV != production` or `DEBUG=true`).

## Running Tests

Tests run against an isolated in-memory SQLite database via `app.dependency_overrides[get_db]` and never touch `ai_finance_db`:

```powershell
.\.venv\Scripts\pytest.exe backend\tests -v
```

## Database Safety Guarantees

- `Base.metadata.create_all()` is never called.
- No migrations, DDL statements, or seed/dummy records are executed.
- Database credentials are read from `backend/.env` and never hardcoded or logged.
