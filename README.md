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
├── docs/
│   └── architecture/           # Architecture diagrams, specifications, and contracts
├── client/                     # Active React 19 + Vite frontend application
├── server/                     # Active Node.js + Express + WebSocket backend API
├── backend/                    # Backend directory specification
├── frontend/                   # Frontend directory specification
├── docker-compose.yml          # Container orchestration for Client & Server
├── PROJECT_DOCUMENTATION.md    # Comprehensive system & route documentation
└── cleaner.py                  # IELTS dataset cleaning & formatting utility
```

---

## 🚀 Quick Start

### 1. Environment Configuration
Ensure `.env` files exist in both `client/` and `server/`:

In `server/.env`:
```env
PORT=5000
MONGO_URI=mongodb://127.0.0.1:27017/english
CLIENT_ORIGIN=http://localhost:5173
JWT_SECRET=your_jwt_secret_here
OPENROUTER_API_KEY_V2=your_openrouter_api_key
OPENROUTER_MODEL=openai/gpt-4.1-mini
```

In `client/.env`:
```env
VITE_API_URL=http://localhost:5000/api/v1
VITE_WS_URL=ws://localhost:5000/ws/exam-phone-lock
```

### 2. Run with Docker Compose
```bash
docker compose up --build
```

### 3. Or Run Locally

**Backend:**
```bash
cd server
npm install
npm run dev
```

**Frontend:**
```bash
cd client
npm install
npm run dev
```

The frontend will run at `http://localhost:5173` and the backend at `http://localhost:5000`.

---

## 📖 Documentation & Agent System
- Detailed system architecture and complete route lists: [PROJECT_DOCUMENTATION.md](./PROJECT_DOCUMENTATION.md)
- Multi-Agent specifications: [.agents/AGENTS.md](./.agents/AGENTS.md)
- Module interfaces and contracts: [.agents/skills/modular-monolith/references/module-contracts.md](./.agents/skills/modular-monolith/references/module-contracts.md)
