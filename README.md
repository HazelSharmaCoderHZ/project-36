# Vibly — Project 36

**Share better. Connect smarter.**

Vibly is the working product name for **Project 36 — Large-Scale Social Media Sentiment and Opinion Mining**, an academic project. Vibly is a provisional brand name pending commercial name clearance.

The product direction is an Instagram-inspired social media application with a clean white interface and `#635BDB` as its primary accent colour. Image-based posts, user profiles, likes, comments, follows, and user search are essential product features. BeforePost and CommentPilot remain the core AI differentiators, focused on helping users improve posts and compose comments. These are product objectives; they are not implemented in this foundation build.

## Project constraints

- Budget: ₹0; no paid APIs or services
- Schedule: 30 days, 90 minutes per day (45 hours total)
- Team: sole developer
- Development environment: Windows, 16 GB RAM, Intel UHD Graphics 620
- ML approach: CPU-first
- Hadoop is outside the current scope

The current foundation contains a React + Vite frontend, a FastAPI health endpoint, and a page that checks the actual backend connection. Authentication, social features, analytics, and ML have not been implemented.

## Requirements

- Windows 10 or 11
- Node.js 20.19+ or 22.12+ and npm
- Python 3.11+
- PowerShell

## Setup

Open PowerShell in the project directory:

```powershell
cd C:\Users\Dell\Documents\project-36
```

Create and activate a local Python environment, then install the backend dependencies:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
```

If PowerShell blocks activation, invoke the environment's Python directly as `\.venv\Scripts\python.exe`.

Install frontend dependencies locally:

```powershell
npm install
```

No global packages or system settings are required.

## Run locally

Use two PowerShell windows, both opened in the project directory. Activate `.venv` in each window if using the `python` command.

In the first window, start the API:

```powershell
python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

In the second window, start Vite:

```powershell
npm run dev
```

Open <http://127.0.0.1:5173>. The page requests `GET http://127.0.0.1:8000/api/health` and displays whether the backend responded successfully. The endpoint is also available at <http://127.0.0.1:8000/api/health>.

The frontend defaults to the API URL above. To use a different local API URL, copy `.env.example` to `.env`, update `VITE_API_URL`, and restart Vite. Set backend `CORS_ORIGINS` to the comma-separated frontend origins if Vite runs on a different origin; its default allows `127.0.0.1:5173` and `localhost:5173`.

## Verify

With backend dependencies installed:

```powershell
python -m pytest
```

With frontend dependencies installed:

```powershell
npm run build
```

## Project areas

- `backend/` — FastAPI application and Python requirements
- `src/` — React application and Tailwind CSS entry point
- `ml/` — reserved for future CPU-friendly model work
- `big_data/` — reserved for future data-processing work
- `federated_learning/` — reserved for future exploration
- `data/` — local datasets (ignored by Git)
- `tests/` — automated backend tests
- `docs/` — project documentation

See [PROJECT_PROGRESS.md](PROJECT_PROGRESS.md) for Day 1 scope and verification status.
