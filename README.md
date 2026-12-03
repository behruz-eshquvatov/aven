# IELTS Preparation and Performance Analysis Platform

A web-based IELTS preparation platform designed for controlled, realistic examination practice, anti-cheating enforcement, automated AI writing diagnostic evaluations, and structured teacher oversight.

---

## 🌟 Core Features

- **Strict Examination Integrity:** Multi-factor anti-cheating featuring **Phone Lock via WebSockets**, fullscreen lock, tab-switch penalties, and auto-submission on focus loss.
- **Section Practice & Full Mocks:**
  - **Listening:** Full 40-question mock exams, By-Part practice, and audio streaming.
  - **Reading:** Split-screen layout (passage & questions), inline highlighting, authentic IELTS question formats.
  - **Writing (Tasks 1 & 2):** Real-time word counter, timer, and instant 4-criteria AI evaluation (TA/TR, CC, LR, GRA) via OpenRouter.
- **Teacher Classroom Management:** Class cohorts, homework assignment tracking, student audits, and automated risk scoring (`clean`, `low`, `medium`, `high`).
- **Student Performance Analytics:** Weekly/monthly/lifetime band score progression curves, error breakdown tables, and daily study activity heatmaps.
- **Super Admin CMS:** Content ingestion suite with OCR parsing for reading passages, listening blocks, and visual charts.

---

## 📂 Project Structure

```
your-ielts-project/
├── .agents/                    # Autonomous engineering agent team & rules
│   ├── AGENTS.md               # Team overview and collaboration protocols
│   ├── rules/                  # Architecture, backend conventions, security, testing
│   ├── skills/                 # Shared domain skills (FastAPI, Modular Monolith, MongoDB, etc.)
│   ├── agents/                 # Specialized agent personas (Architects, Security, Testing)
│   └── mcp_config.json         # MCP server tooling configuration
├── client/                     # React frontend
├── backend/                    # FastAPI backend and WebSocket server
├── python-service/             # Writing Task 2 scoring service
├── docker-compose.yml          # Frontend and backend containers
└── PROJECT_DOCUMENTATION.md    # System and route documentation
```

---

## 🚀 Quick Start

### 1. Environment configuration

Copy `backend/.env.example` to `backend/.env` and set your MongoDB connection and JWT secrets.

### 2. Run with Docker Compose

Set `STAGING_MONGO_URI` in the project root `.env` to a database the backend container can reach. Set `ALLOW_MOCK_EVALUATION=true` in `backend/.env` for a local demo. Docker Compose runs the backend in production mode and requires distinct JWT secrets at least 32 bytes long.

```bash
docker compose up --build
```

### 3. Run locally without containers

Start the backend from the `backend/` directory:

```bash
pip install -e .
python -m uvicorn app.main:app --port 8000
```

Start the frontend from the `client/` directory:

```bash
npm ci
npm run dev
```

Open `http://localhost:5173`. Vite forwards API and WebSocket traffic to FastAPI on port 8000.

---

## 📖 Documentation & Agent System
- Detailed system architecture and complete route lists: [PROJECT_DOCUMENTATION.md](./PROJECT_DOCUMENTATION.md)
- Multi-Agent specifications: [.agents/AGENTS.md](./.agents/AGENTS.md)
- Module interfaces and contracts: [.agents/skills/modular-monolith/references/module-contracts.md](./.agents/skills/modular-monolith/references/module-contracts.md)
