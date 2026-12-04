# Bill Creep Finder (Prototype)

A recurring-bill and subscription intelligence web application built for Indian consumers to detect silent price hikes, hidden fee additions, and expiring introductory offers across UPI AutoPay, Google Play, Apple App Store, and direct card mandates.

---

## Core Features

* **Authentication & Session Management:** User registration and login backed by Argon2 password hashing (`argon2-cffi`) and stateless HS256 JWT access tokens (15-minute expiry) and refresh tokens (7-day expiry) with token rotation.
* **Annualized Bill Leak & Creep Score:** Compares month-over-month line items to surface exact rupee deltas, percentage hikes, annualized yearly drains (`monthly_delta * 12`), and a 0–100 **Creep Score** (`Stable`, `Low`, `Medium`, `High`).
* **Line-Item Creep Breakdown:** Pinpoints whether a hike came from a base plan increase, a newly added charge (such as a network admin fee), or an expired promotional discount.
* **Promo Step-Up Alerts:** Flags introductory pricing tiers before they expire, showing days remaining alongside the upcoming monthly and annual jump.
* **Action Center & Decision Tracking:** Provides tailored cancellation/mandate-revocation playbooks for UPI AutoPay, Google Play, Apple App Store, and Card/Direct billing, and lets users log decisions (`Active`, `Downgraded`, `Cancelled`).
* **Demo & Privacy Controls:** Includes pre-seeded sample Indian recurring bills (`ACT Fiber Broadband`, `Cloud Drive 2TB`, `StreamPlus 4K`), one-click demo reset, and full data purge.

---

## Tech Stack

* **Backend:** Python 3.12, FastAPI, SQLAlchemy ORM, SQLite (`bill_creep.db`), Pydantic, PyJWT, `argon2-cffi`, `python-dotenv`, Uvicorn
* **Frontend:** React (Vite JSX), Fetch API, custom CSS (`App.css` / `index.css`) with in-memory token state (no `localStorage`)

---

## Project Structure

```text
bill-creep-finder-prototype/
├── prototype-backend/
│   ├── main.py          # FastAPI routes, CORS config, and request schemas
│   ├── functions.py     # SQLAlchemy models, JWT/Argon2 auth, creep analytics, and demo seeding
│   └── bill_creep.db    # Local SQLite database (auto-created on startup)
└── prototype-frontend/
    └── src/
        ├── App.jsx      # Auth screen, KPI dashboard, subscription tracker, and Action Center
        ├── App.css      # Component layout and alert styling
        └── index.css    # Global theme variables and base styles
```

---

## Setup & Running Locally

### 1. Backend (`prototype-backend`)

```powershell
cd prototype-backend
python -m venv venv
venv\Scripts\activate
pip install fastapi uvicorn sqlalchemy pydantic PyJWT argon2-cffi python-dotenv
```

*(Optional)* Create a `.env` file in `prototype-backend/` to set a custom JWT secret:
```env
SECRET_KEY=your-secret-key-here
```

Start the FastAPI server:
```powershell
uvicorn main:app --reload
```
The API runs at `http://127.0.0.1:8000` (interactive docs at `http://127.0.0.1:8000/docs`) and automatically initializes `bill_creep.db` with sample subscriptions.

### 2. Frontend (`prototype-frontend`)

```powershell
cd prototype-frontend
npm install
npm run dev
```
Open the local Vite URL (typically `http://localhost:5173`), register an account or log in, and explore the dashboard.

---

## API Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/auth/register` | Register a new user (`user_name`, `password`) with Argon2 hashing |
| `POST` | `/auth/login` | Authenticate user and issue JWT `access_token` & `refresh_token` |
| `POST` | `/auth/refresh` | Validate `refresh_token` and issue rotated access & refresh tokens |
| `GET` | `/dashboard` | Fetch KPIs (annual leak, flagged hikes, avg Creep Score, promo alerts) and subscriptions |
| `POST` | `/subscriptions` | Add a new recurring service and payment method |
| `POST` | `/subscriptions/{sub_id}/bills` | Log a monthly bill with line items and compare against the previous bill |
| `PATCH` | `/subscriptions/{sub_id}/action` | Update subscription decision status (`Active`, `Downgraded`, `Cancelled`) |
| `POST` | `/reset-demo` | Clear current records and restore default sample subscriptions |
| `DELETE` | `/purge` | Permanently delete all stored subscription and bill records |