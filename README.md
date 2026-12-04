# Bill Creep Finder (Prototype v0.1)

A privacy-first recurring subscription and UPI AutoPay leak detector. Bill Creep Finder compares monthly bills line-by-line, calculates the 12-month annualized financial leak and **Creep Score**, warns before introductory offers expire, and provides step-by-step **Action Center** playbooks for UPI AutoPay, Google Play, and the Apple App Store.

---

## Key Features

- **Privacy-First Architecture:** No bank logins or SMS/email scraping—runs locally using user-entered bill records and SQLite, with one-click data purge.
- **Line-Item Diff Engine:** Identifies exact causes of price increases (e.g., expired promo discounts, newly added fees, or base tier hikes) instead of generic total-only alerts.
- **Annualized Leak & Creep Score:** Quantifies the 12-month cost (`₹/yr`) and assigns a severity score (`0–100`) to prioritize action.
- **Promo Expiry Warnings:** Flags active introductory offers and shows the upcoming monthly/annual step-up before renewal.
- **Action Center & Decision Log:** Provides tailored cancellation/mandate revocation steps and recalculates total savings when you mark a plan as **Downgraded** or **Cancelled**.

---

## Project Structure

```text
bill-creep-finder-prototype/
├── backend/
│   ├── requirements.txt      # FastAPI, Uvicorn, SQLAlchemy, Pydantic
│   ├── functions.py          # SQLite models, Creep Score engine, playbooks, demo seeder
│   └── main.py               # REST API endpoints & CORS setup
├── frontend/                 # (or prototype-frontend/)
│   ├── package.json
│   └── src/
│       ├── App.jsx           # Single-page React prototype dashboard
│       └── App.css           # Dark-mode prototype styling
├── .gitignore
└── README.md
```

---

## Prerequisites

- **Python** 3.10 or higher
- **Node.js** 18 or higher (with `npm`)

---

## Quick Start Guide

You will need **two terminals**—one for the FastAPI backend and one for the React + Vite frontend.

### 1. Run the Backend (FastAPI)

1. Navigate to the `backend` folder:
   ```bash
   cd backend
   ```

2. Create and activate a virtual environment:
   * **Windows (PowerShell):**
     ```powershell
     python -m venv .venv
     .venv\Scripts\activate
     ```
   * **macOS / Linux:**
     ```bash
     python3 -m venv .venv
     source .venv/bin/activate
     ```

3. Install Python dependencies:
   ```bash
   pip install -r requirements.txt
   ```

4. Start the FastAPI server:
   ```bash
   uvicorn main:app --reload
   ```
   * The API runs at **`http://127.0.0.1:8000`**.
   * Interactive API docs (Swagger UI) are available at **`http://127.0.0.1:8000/docs`**.
   * On first startup, `bill_creep.db` is created automatically and pre-seeded with three demo scenarios.

---

### 2. Run the Frontend (React + Vite)

1. Open a **second terminal**, navigate to your frontend directory (`frontend` or `prototype-frontend`), and install packages:
   ```bash
   cd frontend
   npm install
   ```

2. Start the Vite development server:
   ```bash
   npm run dev
   ```

3. Open the local URL shown in the terminal (typically **`http://localhost:5173`**) in your browser.

---

## Pre-Seeded Demo Scenarios

Out of the box, the prototype loads three realistic recurring bill cases:

1. **ACT Fiber Broadband (`₹999 → ₹1,149/mo` | UPI AutoPay):** Detects a `+₹150/mo` (`+₹1,800/yr`) leak caused by an expired `-₹100` promo discount and a new `+₹50` Network Admin Fee.
2. **Cloud Drive 2TB (`₹199 → ₹279/mo` | Google Play):** Detects a `+₹80/mo` (`+₹960/yr`) storage tier price hike.
3. **StreamPlus 4K (`₹149 → ₹299/mo` | UPI AutoPay):** Triggers a 6-day warning before an introductory offer steps up by `+₹150/mo` (`+₹1,800/yr`).

Use **Reset Demo Bills** in the top bar anytime to restore the initial demo dataset, or **Purge All Data** to wipe all local records.

---

## API Endpoints Overview

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/dashboard` | Returns KPI totals (`total_annual_leak`, `flagged_count`, `average_creep_score`) and analyzed subscriptions. |
| `POST` | `/subscriptions` | Adds a new recurring subscription service. |
| `POST` | `/subscriptions/{sub_id}/bills` | Logs a monthly bill with line items and compares it against the previous bill. |
| `PATCH` | `/subscriptions/{sub_id}/action` | Updates user status (`Active`, `Downgraded`, or `Cancelled`) and recalculates annual leak. |
| `POST` | `/reset-demo` | Resets the SQLite database back to the 3 pre-seeded demo subscriptions. |
| `DELETE` | `/purge` | Permanently deletes all stored subscriptions and bills. |