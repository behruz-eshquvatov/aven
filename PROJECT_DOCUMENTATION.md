# IELTS Preparation and Performance Analysis Platform — Comprehensive System Documentation

> **Last Updated:** November 2026  
> **Status:** Active Development & Operational MVP  
> **Stack:** React 19, Vite, Tailwind CSS, Node.js, Express.js, MongoDB (Mongoose), WebSockets, OpenRouter AI

---

## Table of Contents
1. [Project Purpose & Core Vision](#1-project-purpose--core-vision)
2. [System Architecture & Technology Stack](#2-system-architecture--technology-stack)
3. [Project Directory & File Structure](#3-project-directory--file-structure)
4. [Connections, Data Flow & Anti-Cheating Pipeline](#4-connections-data-flow--anti-cheating-pipeline)
5. [Complete Route Catalog (Frontend & Backend)](#5-complete-route-catalog-frontend--backend)
6. [Student Side: Implemented Modules & Experience](#6-student-side-implemented-modules--experience)
7. [Teacher Side: Implemented Modules & Capabilities](#7-teacher-side-implemented-modules--capabilities)
8. [Super Admin Side: Content Ingestion & CMS](#8-super-admin-side-content-ingestion--cms)
9. [What We Currently Have vs. What Should Be Done (Roadmap)](#9-what-we-currently-have-vs-what-should-be-done-roadmap)

---

## 1. Project Purpose & Core Vision

### The Core Problem
Traditional IELTS preparation platforms (and offline tutoring) suffer from three critical flaws:
1. **Lack of Examination Integrity:** Homework and practice tests are done unmonitored. Students look up answers, use translation tools, or copy-paste text, giving tutors an inflated, inaccurate view of student readiness.
2. **Superficial Scoring:** Simple mock tests provide a raw band score (e.g., 6.0) without diagnosing *why* the student failed (was it poor time management, missing specific question types like True/False/Not Given, lexical deficits, or off-topic essay development?).
3. **Disconnected Teacher Oversight:** Teachers spend countless hours grading repetitive assignments manually without systemic behavioral tracking (time spent per question, revisions made, tab switching, or homework consistency).

### The Solution
This platform is a **controlled, evidence-based IELTS performance optimization ecosystem**. It provides:
- **Strict Exam Conditions:** Multi-factor anti-cheating mechanisms including **Exam Phone Lock via WebSockets**, fullscreen enforcement, tab-switch penalties, and auto-submission on lost focus.
- **Micro-Skill & Full-Test Practice:** Supports **Listening**, **Reading**, and **Writing (Tasks 1 & 2)** in both modular bite-sized practice and full authentic test simulations.
- **AI-Powered Writing Diagnostics:** Automated 4-criteria IELTS evaluation (Task Achievement/Response, Coherence & Cohesion, Lexical Resource, Grammatical Range & Accuracy) powered by Large Language Models via OpenRouter.
- **Teacher Classroom Management:** Centralized class cohorts, homework unit distribution, student attempt audits, risk signal flags, and performance analytics.
- **Data-Driven Diagnostics:** Heatmaps, band progression curves, and subskill mistake counters that reveal patterns in student weaknesses over time.

---

## 2. System Architecture & Technology Stack

```mermaid
flowchart TB
    subgraph ClientLayer ["Client Layer (React 19 + Vite)"]
        UI["Tailwind CSS UI & Lucide Icons"]
        Router["React Router v6"]
        I18n["Language Context (EN / UZ)"]
        StateService["Services (studentService, teacherService, superAdminService)"]
        WSClient["WebSocket Client (Phone Lock)"]
    end

    subgraph GatewayLayer ["Reverse Proxy & Network"]
        DockerCompose["Docker Compose"]
        Nginx["Nginx (Client Static Host & Proxy)"]
    end

    subgraph ServerLayer ["Backend Layer (Node.js + Express)"]
        ExpressApp["Express REST API (/api/v1)"]
        AuthMiddleware["JWT Auth & Role Authorization"]
        WSGateway["WebSocket Gateway (/ws/exam-phone-lock)"]
        subgraph Services ["Core Services"]
            AIVal["Writing AI Evaluation (OpenRouter)"]
            RiskEngine["Risk Analysis Service"]
            AnalyticsEngine["Student Analytics & Heatmap Service"]
            HomeworkEngine["Teacher Class Homework Service"]
        end
    end

    subgraph DataLayer ["Persistence & External Services"]
        MongoDB[(MongoDB Database: 'english')]
        OpenRouterAPI["OpenRouter AI (GPT-4.1-mini)"]
    end

    ClientLayer <--> Nginx
    Nginx <--> ExpressApp
    WSClient <--> WSGateway
    ExpressApp --> AuthMiddleware
    ExpressApp --> Services
    Services --> MongoDB
    AIVal --> OpenRouterAPI
```

### Stack Breakdown

| Layer | Technologies Used | Key Libraries & Tools |
| :--- | :--- | :--- |
| **Frontend** | React 19, Vite, Tailwind CSS | `react-router-dom`, `lucide-react`, `recharts`, `qrcode.react`, `canvas-confetti`, `clsx`, `tailwind-merge` |
| **Backend** | Node.js, Express.js | `mongoose`, `jsonwebtoken`, `bcrypt`, `cors`, `cookie-parser`, `morgan`, `ws` (WebSockets), `dotenv` |
| **Database** | MongoDB (v6/v7) | Mongoose schemas with indexed querying, aggregate analytics, embedded subdocuments |
| **AI Integration** | OpenRouter AI Gateway | Models: `openai/gpt-4.1-mini` for Writing Task 1 & 2 evaluation; OCR/Multimodal for SuperAdmin content ingestion |
| **Infrastructure** | Docker, Nginx | Multi-stage Docker builds, `docker-compose.yml`, health checks, PWA Service Worker |

---

## 3. Project Directory & File Structure

```
english/
├── client/                     # Frontend Single Page Application
│   ├── public/                 # Favicons, web manifest, sound effects, PWA assets
│   ├── src/
│   │   ├── app/                # Application entry and routing
│   │   │   └── router.jsx      # Central React Router configuration
│   │   ├── components/         # Reusable UI component modules
│   │   │   ├── auth/           # Role-based route guards and auth components
│   │   │   ├── common/         # Error boundaries, modals, utility widgets
│   │   │   ├── landing/        # Marketing and landing page components
│   │   │   ├── layout/         # Navigation bars, breadcrumbs, sidebar, PWA prompts
│   │   │   ├── student/        # Student dashboard, charts, heatmaps, task cards
│   │   │   ├── teacher/        # Teacher classroom panels, student directory tables
│   │   │   └── ui/             # Core atomic design components (buttons, badges, inputs)
│   │   ├── context/            # Global React context (LanguageContext EN/UZ)
│   │   ├── data/               # Translation dictionaries and mock configurations
│   │   ├── hooks/              # Custom React hooks (body lock, heatmap tracker, device)
│   │   ├── layouts/            # AppFrame, SiteLayout, StudentLayout, TeacherLayout
│   │   ├── lib/                # API client (Axios), Auth session storage, token refresh
│   │   ├── pages/              # Primary route screens
│   │   │   ├── student/        # 25+ student screens (dashboard, tests, results, analytics)
│   │   │   ├── teacher/        # 9 teacher screens (classes, live overview, students, profile)
│   │   │   ├── AuthPage.jsx    # Student registration & login
│   │   │   ├── TeacherRegistrationPage.jsx # Teacher onboarding & authentication
│   │   │   ├── ExamPhoneLockPage.jsx       # QR / Mobile locking screen
│   │   │   └── SuperAdmin*.jsx # Administrative ingestion panels
│   │   ├── services/           # HTTP API services (student, teacher, superadmin)
│   │   └── utils/              # Device detection, fullscreen management, formatters
│   ├── package.json
│   └── vite.config.js
│
├── server/                     # Backend API & WebSocket Server
│   ├── config/
│   │   └── db.js               # MongoDB connection logic with DNS fallback
│   ├── controllers/            # Route request handlers
│   │   ├── authController.js   # JWT sign-in, sign-up, OTP verification, password reset
│   │   ├── studentController.js# Dashboard, daily tasks, heatmap, analytics
│   │   ├── teacherClassController.js        # Class CRUD, student invitations, messaging
│   │   ├── teacherStudentDirectoryController.js # Teacher student audits & phone exemptions
│   │   ├── readingController.js             # Reading tests, passage retrieval, grading
│   │   ├── listeningTestController.js       # Listening full tests & part handling
│   │   ├── listeningBlockController.js      # Listening question blocks & audio streaming
│   │   ├── writingTask1Controller.js        # Visual prompt retrieval & storage
│   │   ├── writingTask1AnalysisController.js# Task 1 AI grading integration
│   │   ├── writingTask2Controller.js        # Task 2 prompt management
│   │   ├── writingTask2AnalysisController.js# Task 2 AI grading integration
│   │   ├── superAdminController.js          # Ingestion, OCR parsing, audio uploads
│   │   └── organizationController.js        # School / multi-tenant management
│   ├── middleware/
│   │   └── authMiddleware.js   # JWT authentication, role authorization, ownership checks
│   ├── models/                 # Mongoose schema definitions (25 models)
│   ├── routes/                 # Express route definitions
│   ├── services/               # Core business logic
│   │   ├── writingAiEvaluationService.js    # OpenRouter IELTS grading engine
│   │   ├── examPhoneLockWs.js               # WebSocket server for mobile pairing & lock
│   │   ├── riskAnalysisService.js           # Anti-cheat signal detection & scoring
│   │   ├── studentAnalyticsService.js       # Performance aggregation & heatmap crunching
│   │   └── teacherClassHomeworkService.js   # Class homework tracking & progress metrics
│   ├── utils/                  # Audio streaming, auth tokens, study heatmap normalization
│   ├── server.js               # HTTP + WebSocket server initialization
│   └── package.json
│
├── cleaner.py                  # Python ETL pipeline for IELTS Writing datasets
├── clean_wt2.json / .csv       # Processed dataset of Writing Task 2 essays & criteria
├── docker-compose.yml          # Containerized orchestration for Client & Server
└── project-proposal.md         # Original foundational design specification
```

---

## 4. Connections, Data Flow & Anti-Cheating Pipeline

### 4.1 Authentication & Authorization Pipeline
- **Tokens:** Access Token (short-lived JWT in `Authorization: Bearer <token>`) + Refresh Token (stored in HTTP-only cookie with secure hash in database).
- **Auto-Refresh:** Frontend Axios interceptor in `client/src/lib/apiClient.js` captures `401 Unauthorized`, calls `/api/v1/auth/refresh`, and transparently replays the failed request.
- **Role Guarding:** `RoleProtectedRoute.jsx` checks the user role (`student` vs `teacher`). Mismatched roles redirect immediately to their respective auth pages.

### 4.2 Anti-Cheating & Exam Integrity Architecture
The platform features an advanced, multi-layer exam integrity subsystem:

```mermaid
sequenceDiagram
    autonumber
    actor Student as Student (PC)
    participant Client as Frontend (Vite)
    participant WS as WebSocket Server (/ws/exam-phone-lock)
    actor Phone as Student (Smartphone)
    participant API as Backend REST API

    Student->>Client: Starts Exam (Full Reading / Listening / Writing)
    Client->>Client: Generates Unique Session ID & Enforces Fullscreen
    Client->>WS: Connects WS (role: "pc", sessionId)
    Client-->>Student: Displays QR Code for Phone Lock
    Student->>Phone: Scans QR code with Smartphone Camera
    Phone->>WS: Connects WS (role: "phone", sessionId)
    WS->>Client: Dispatches "PHONE_CONNECTED" & Locks Mobile Screen
    Client->>Student: Exam Questions Revealed; Timer Starts

    alt Student Switches Tab or Leaves Fullscreen
        Client->>Client: Increments blurCount / tabSwitchCount
        Client->>API: Auto-submits test if violation threshold breached
    else Phone Disconnects or Minimizes Browser
        WS->>Client: Dispatches "BREACH_EVENT" (Phone Unlocked / Page Hide)
        Client->>Student: Displays Full-Screen Security Warning & Flags Attempt
    end

    Student->>Client: Submits Exam
    Client->>API: Submits Answers + Timing Data + Security Flags
    API->>API: Risk Engine evaluates points (clean, low, medium, high)
    API-->>Teacher: Flags suspicious signals in Teacher Dashboard
```

1. **Phone Lock Mechanism (`examPhoneLockWs.js`):**
   - When a test begins, a random session ID is paired with a QR code.
   - The student opens `/exam/phone-lock/:sessionId` on their mobile device.
   - The phone UI activates wake-lock, enters fullscreen, and sends continuous heartbeats.
   - If the mobile screen is locked, minimized, or closed, the server detects the socket event and alerts the PC client immediately.
   - Teachers can issue **Phone Exemptions** (temporary or permanent) for students with genuine equipment constraints.
2. **Tab & Window Focus Auditing:**
   - Detects `document.hidden`, `window.blur`, and fullscreen exit.
   - Every tab switch increments `tabSwitchCount` in the attempt payload.
3. **Automated Risk Scoring (`riskAnalysisService.js`):**
   - Attempts are graded on a risk scale (`clean`, `low`, `medium`, `high`) evaluating:
     - Tab switch frequency.
     - Unusually fast submissions (e.g., band 7.5 completed in under 5 minutes).
     - Missing or zero timing metrics.
     - Plagiarism / AI-generated essay signals flagged by the writing evaluator.

---

## 5. Complete Route Catalog (Frontend & Backend)

### 5.1 Frontend Routes (`client/src/app/router.jsx`)

#### Public & Common Routes
| Path | Component | Description |
| :--- | :--- | :--- |
| `/` | `LandingPage.jsx` | Public landing page explaining features and platform value |
| `/student/auth` | `AuthPage.jsx` | Student Sign In, Sign Up, and OTP verification |
| `/teachers/auth` | `TeacherRegistrationPage.jsx` | Teacher Sign In, Sign Up, and Organization selection |
| `/student/forgot-password` | `ForgotPasswordPage.jsx` | Password reset initiation for students |
| `/student/reset-password` | `ResetPasswordPage.jsx` | Password reset completion with token |
| `/teachers/forgot-password`| `ForgotPasswordPage.jsx` | Password reset initiation for teachers |
| `/teachers/reset-password` | `ResetPasswordPage.jsx` | Password reset completion for teachers |
| `/exam/phone-lock/:sessionId?` | `ExamPhoneLockPage.jsx` | Mobile screen locker during active examinations |

#### Student Routes (Guarded: `role === 'student'`)
| Path | Component | Description |
| :--- | :--- | :--- |
| `/student/dashboard` | `StudentDashboardPage.jsx` | Central student hub: daily task, heatmap, targets |
| `/student/dailytasks` | `StudentDailyTasksPage.jsx` | Structured daily homework units & completion state |
| `/student/results` | `StudentResultsPage.jsx` | Results center grouped by skill and test |
| `/student/results/:taskType/:taskMode/:taskRefId` | `StudentTaskResultHistoryPage.jsx` | Specific task attempt history & reviews |
| `/student/tests/listening` | `StudentListeningPage.jsx` | Listening catalog (Full Tests, By Part, Blocks) |
| `/student/tests/listening/full` | `StudentListeningFullTestsPage.jsx` | 40-question full IELTS listening test list |
| `/student/tests/listening/full/:testId` | `StudentListeningFullTestDetailPage.jsx` | Full listening exam simulation interface |
| `/student/tests/listening/by-part` | `StudentListeningByPartPage.jsx` | Filter listening tests by Section 1, 2, 3, or 4 |
| `/student/tests/listening/block/:blockId` | `StudentListeningBlockPage.jsx` | Focused listening block practice |
| `/student/tests/reading` | `StudentReadingPage.jsx` | Reading catalog (Full Tests, Passages, Practice) |
| `/student/tests/reading/full` | `StudentReadingFullTestsPage.jsx` | 3-passage, 40-question authentic reading tests |
| `/student/tests/reading/full/:testId` | `StudentReadingFullPassagesPage.jsx` | Split-screen authentic reading exam interface |
| `/student/tests/reading/by-passage` | `StudentReadingByPassagePage.jsx` | Single passage practice (Passage 1, 2, or 3) |
| `/student/tests/reading/by-passage/:passageId` | `StudentReadingPassageTaskPage.jsx` | Single passage test interface |
| `/student/tests/reading/:practiceKey` | `StudentReadingPracticePage.jsx` | Specific reading question types (Headings, T/F/NG) |
| `/student/tests/writingTask1` | `StudentWritingTask1Page.jsx` | Task 1 catalog grouped by visual chart type |
| `/student/tests/writingTask1/type/:visualType` | `StudentWritingTask1TypePage.jsx` | Charts filtered (Line, Bar, Pie, Map, Process) |
| `/student/tests/writingTask1/:itemId` | `StudentWritingTask1TaskPage.jsx` | Task 1 exam editor with timer & word counter |
| `/student/tests/writingTask2` | `StudentWritingTask2Page.jsx` | Task 2 catalog grouped by essay category |
| `/student/tests/writingTask2/type/:essayType` | `StudentWritingTask2TypePage.jsx` | Essays filtered (Opinion, Discussion, Solution) |
| `/student/tests/writingTask2/:itemId` | `StudentWritingTask2TaskPage.jsx` | Task 2 essay editor with real-time analytics |
| `/student/tests/:testId/result` | `StudentWritingTask2ResultPage.jsx` | Detailed AI evaluation report for writing |
| `/student/analytics` | `StudentAnalyticsPage.jsx` | Deep analytics (band charts, subskills, timelines) |
| `/student/analytics/assistant` | `StudentAnalyticsAssistantPage.jsx`| AI diagnostic study recommendation assistant |
| `/student/profile` | `StudentProfilePage.jsx` | Student profile, target bands, email OTP change |

#### Teacher Routes (Guarded: `role === 'teacher'`)
| Path | Component | Description |
| :--- | :--- | :--- |
| `/teacher/classes` | `TeacherClassesPage.jsx` | List and create classes/cohorts |
| `/teacher/classes/:classId` | `TeacherClassOverviewPage.jsx` | Live classroom overview: homework, members, chat |
| `/teacher/students` | `TeacherStudentsPage.jsx` | Student directory across all managed classes |
| `/teacher/students/:studentId` | `TeacherStudentDetailPage.jsx` | Student deep dive: attempts, risk score, phone bypass |
| `/teacher/profile` | `TeacherProfilePage.jsx` | Teacher account settings & password management |

#### Super Admin Routes (`/super-admin/:password/*`)
| Path | Component | Description |
| :--- | :--- | :--- |
| `/super-admin/:password` | `SuperAdminPage.jsx` | Super admin navigation status hub |
| `/super-admin/:password/listening` | `SuperAdminListeningPage.jsx` | Upload audio, OCR image extraction, create blocks |
| `/super-admin/:password/reading` | `SuperAdminReadingPage.jsx` | Ingest passages, question blocks, and full tests |
| `/super-admin/:password/writing-task1` | `SuperAdminWritingTask1Page.jsx` | Upload chart visuals & create Task 1 prompts |
| `/super-admin/:password/writing-task2` | `SuperAdminWritingTask2Page.jsx` | Add Task 2 prompts, extract from images/text |
| `/super-admin/:password/daily-units` | `SuperAdminDailyUnitsPage.jsx` | Curriculum builder: group tasks into Daily Units |
| `/super-admin/:password/organizations` | `SuperAdminOrganizationsPage.jsx`| Manage language schools & institutional tenants |

---

### 5.2 Backend API Routes (`/api/v1`)

```
/api/v1
├── /auth
│   ├── POST /register/start              # Initiate registration with email OTP
│   ├── POST /register/verify-otp         # Verify OTP and finalize student/teacher creation
│   ├── POST /login                       # Authenticate and receive JWT tokens
│   ├── POST /refresh                     # Refresh access token from HTTP-only cookie
│   ├── POST /logout                      # Revoke session and clear cookies
│   ├── POST /forgot-password             # Send password recovery email
│   ├── POST /reset-password              # Update password with recovery token
│   └── GET  /me                          # Return current authenticated user profile
│
├── /students
│   ├── GET  /me/dashboard                # Student dashboard metrics & active assignments
│   ├── GET  /me/daily-tasks              # Today's daily task unit and progress
│   ├── POST /me/daily-tasks/attempts     # Submit completion of a daily unit task
│   ├── GET  /me/results                  # Results center: tests, bands, completion dates
│   ├── GET  /me/results/:id/attempts     # List of historical attempts for a test
│   ├── GET  /me/analytics                # Detailed performance metrics (week/month/lifetime)
│   ├── POST /me/study-activity/visit     # Record daily study session
│   ├── POST /me/study-activity/task-time # Log minutes spent practicing
│   ├── GET  /me/study-activity/heatmap   # Study activity heatmap data
│   ├── GET  /me/profile                  # Get student profile & target scores
│   ├── PATCH/me/profile                  # Update target scores & bio
│   └── POST /me/profile/email/request-otp# Request OTP for email change
│
├── /student
│   ├── GET  /notifications               # Student notification feed
│   ├── PATCH/notifications/:id/read      # Mark notification as read
│   ├── POST /class-join-requests/:id/respond # Accept/decline class invitation
│   ├── GET  /classes/memberships         # List joined classes
│   └── POST /classes/:id/leave           # Leave a class
│
├── /teacher
│   ├── GET  /classes                     # List classes owned by teacher
│   ├── POST /classes                     # Create a new class cohort
│   ├── GET  /classes/:classId            # Get class details
│   ├── PUT  /classes/:classId            # Edit class details
│   ├── DELETE /classes/:classId          # Delete class cohort
│   ├── GET  /classes/:classId/overview   # Real-time homework completion summary
│   ├── GET  /classes/:classId/homework-units # Assigned daily units and progress
│   ├── GET  /classes/:classId/students   # Students enrolled in class
│   ├── POST /classes/:classId/students/invite # Invite student to class
│   ├── DELETE /classes/:classId/students/:id # Remove student from class
│   ├── POST /classes/:classId/message    # Send broadcast message to class members
│   ├── GET  /students                    # Directory of all teacher's students
│   ├── GET  /students/:id/attempts       # Detailed attempt list for a specific student
│   ├── GET  /students/:id/attempts/:attemptId # View exact student test paper & answers
│   ├── PATCH/students/:id/phone-exemption# Grant/revoke phone lock exemption
│   ├── GET  /notifications               # Teacher notification inbox
│   └── GET  /me/profile                  # Teacher profile & organization data
│
├── /listening-tests & /listening-blocks
│   ├── GET  /listening-tests             # List full listening tests
│   ├── GET  /listening-tests/:id         # Get full listening test questions
│   ├── POST /listening-tests/:id/submit  # Submit full listening test attempt
│   ├── GET  /listening-blocks/families   # List question type families (MCQ, Completion)
│   ├── GET  /listening-blocks/:id        # Get listening question block
│   ├── GET  /listening-blocks/:id/audio  # Stream listening audio track
│   └── POST /listening-blocks/:id/submit # Grade listening block attempt
│
├── /reading
│   ├── GET  /reading/full-tests          # List full reading tests
│   ├── GET  /reading/full-tests/:id      # Get full reading test (3 passages, 40 questions)
│   ├── POST /reading/full-tests/:id/submit # Submit and auto-grade reading attempt
│   ├── GET  /reading/passages-with-blocks# List passages for modular practice
│   └── GET  /reading/practice            # Filter reading by question types
│
├── /writing-task1 & /writing-task2
│   ├── GET  /writing-task1/items         # List Task 1 visual prompts
│   ├── GET  /writing-task1/visuals/:id   # Stream chart image file
│   ├── POST /writing-task1/analyses      # AI evaluate Task 1 essay via OpenRouter
│   ├── GET  /writing-task2/items         # List Task 2 essay questions
│   └── POST /writing-task2/analyses      # AI evaluate Task 2 essay via OpenRouter
│
└── /super-admin
    ├── GET  /:password                   # Verify super admin access
    ├── POST /:password/listening         # Upload audio files
    ├── POST /:password/listening/blocks/extract # AI/OCR parse listening blocks
    ├── POST /:password/reading/passages/extract # AI/OCR parse reading passages
    ├── POST /:password/writing-task1/extract    # OCR parse visual prompts
    ├── POST /:password/daily-units       # Create and publish Daily Task Units
    └── GET  /:password/organizations     # Manage institutional organizations
```

---

## 6. Student Side: Implemented Modules & Experience

### 1. Goal Setting & Smart Dashboard
- Students set **target band scores** for each section (e.g., Overall: 7.5, L: 8.0, R: 7.5, W: 7.0).
- **Daily Unit Progress:** Highlights today's assigned homework tasks with active status badges (`Pending`, `In Progress`, `Completed`).
- **Interactive Heatmap:** Visualizes daily study consistency, task minutes completed, and streak preservation.

### 2. Examination Practice Modules
- **Listening Practice:**
  - *Full Mock Tests:* 4 parts, 40 questions, sequential audio playback without pause/rewind to emulate test day.
  - *By-Part & Question Families:* Practice Section 1 Form Completion or Section 3 Multiple Choice specifically.
  - *Instant Scoring:* Auto-grades spelling-tolerant answers, computes band score, and stores detailed answer keys.
- **Reading Practice:**
  - *Split-Pane Layout:* Passage on the left with independent scrolling; question form on the right.
  - *Highlighter & Note-Taking:* Inline text highlighting support.
  - *Diverse Question Types:* Matching Headings, True/False/Not Given, Summary Completion, Multiple Choice.
- **Writing Practice (Tasks 1 & 2):**
  - *Authentic Word Counter & Timer:* Counts words in real time with visual alerts if below the 150/250 word requirement.
  - *AI Evaluation:* Within seconds of submission, the OpenRouter engine provides:
    - **Overall Band** + Individual scores for **TR/TA, CC, LR, GRA**.
    - **Strengths & Weaknesses:** Explicitly stated with paragraph citations.
    - **Sentence-Level Fixes:** Grammatical rewrites and advanced lexical alternatives.
    - **Off-Topic & AI Checks:** Warnings if prompt requirements were missed.

### 3. Results Center & Diagnostic Analytics
- Detailed attempt history with exact mistakes highlighted.
- Filter analytics across **Week**, **Month**, or **Lifetime**.
- Subskill error breakdown identifying whether mistakes stem from vocabulary, grammar, inference, or timing.

---

## 7. Teacher Side: Implemented Modules & Capabilities

### 1. Cohort & Class Management
- Teachers create classes (e.g., *IELTS Morning Intensive - Cohort B*).
- Invite students via email or student ID.
- Send broadcast notifications and messages directly to class members.

### 2. Homework Unit Delivery
- Homework is managed through **Daily Task Units** (e.g., Unit 12: Passage 2 Reading + Task 2 Essay).
- Real-time progress table displays which students have completed the unit, their band score, and total time taken.

### 3. Student Inspection & Audit
- Deep dive into any student's complete profile.
- View exact answers submitted on tests.
- Read student essays alongside the AI evaluation report and teacher grading notes.

### 4. Integrity & Risk Dashboard
- Visual risk flags (`Clean`, `Low`, `Medium`, `High`) generated per student attempt based on:
  - Tab switches during tests.
  - Unusually rapid completion times.
  - Suspicious text patterns in writing.
  - Phone lock breach signals.
- Ability to issue or revoke **Phone Exemptions** for students without a second device.

---

## 8. Super Admin Side: Content Ingestion & CMS

- **Password Protected CMS:** Simple, secure administrative gateway at `/super-admin/:password`.
- **Multimodal AI Content Ingestion:**
  - Ingest listening audio files with direct chunk streaming.
  - Upload textbook photos/scans: the integrated OCR pipeline automatically extracts reading passages, questions, options, and answer keys into database records.
- **Daily Unit Assembler:**
  - Combine listening blocks, reading passages, and writing prompts into ordered Daily Units for systematic student progression.
- **Multi-Tenant Organizations:**
  - Onboard educational centers, academies, and private IELTS schools.

---

## 9. What We Currently Have vs. What Should Be Done (Roadmap)

### Feature Comparison Matrix

| Feature / Domain | Current Implementation Status | What We Have | What Should Be Done (Action Items) |
| :--- | :---: | :--- | :--- |
| **Authentication & Users** | **Complete (95%)** | JWT + Refresh Cookie, Email OTP verification, Password Reset, Student/Teacher/SuperAdmin roles | Implement Social OAuth (Google/Apple login); add organization admin role |
| **Exam Integrity (Anti-Cheat)** | **Advanced (90%)** | Phone Lock via WebSockets, Fullscreen lock, Tab-switch blur tracking, Automated Risk Analysis | Add webcam proctoring option; native mobile app wrapper |
| **Listening Module** | **Complete (90%)** | Full tests (1-4), By-Part practice, Block practice, audio streaming, band calculation | Audio speed control (0.75x, 1.0x, 1.25x) for training mode; bookmarking audio timestamps |
| **Reading Module** | **Complete (90%)** | Split-pane view, Full tests (40 Qs), Passage-by-Passage mode, question families, auto-grade | Passage text search (`Ctrl+F`), adjustable font size, night mode reading toggle |
| **Writing Module** | **Advanced (90%)** | Tasks 1 & 2, prompt catalogs, real-time word counter, OpenRouter AI 4-criteria evaluation | Manual teacher override grading & inline annotation comments on student essays |
| **Speaking Module** | **Planned (0%)** | Excluded from MVP by design specification | **Build Speaking Section:** Audio recorder, WebRTC/AI speech-to-text, pronunciation & fluency scoring |
| **Teacher Management** | **Functional (85%)** | Class creation, student invites, homework tracking, risk flags, student detail audits | Enable teachers to create *custom* homework tests instead of using only system Daily Units |
| **Analytics & Reporting** | **Advanced (85%)** | Band curves, time tracking, subskill weakness tables, study heatmap | PDF report export for students/parents; predictive IELTS test-date readiness calculator |
| **Subscriptions & Billing** | **Mocked / Schema (30%)** | Database schemas for subscriptions, payment cards, billing invoices | **Integrate Live Payment Gateway** (Stripe, Payme, Click) with webhook fulfillment |
| **Mobile Responsiveness** | **Functional (75%)** | Adaptive layouts, mobile navigation drawer, Phone Lock screen | Optimize split-screen reading passage UI for tablets and smaller screens |
| **Notification System** | **Functional (70%)** | In-app notification bell and database models | Add automated email digests (e.g., "Homework overdue", "New exam graded") |

---

## 10. Summary & Immediate Next Steps

The IELTS Preparation and Performance Analysis Platform has moved past a standard MVP into a feature-rich, operational system. The core engines—**controlled exam environment with Phone Lock WebSockets**, **automated multi-criteria AI writing evaluation**, **comprehensive reading/listening workflows**, and **teacher classroom supervision**—are implemented and connected.

### Recommended Priority Queue:
1. **Teacher Manual Essay Review:** Allow teachers to view student essays, leave inline highlighted feedback, and override AI band scores.
2. **Speaking Section Exploration:** Prototype Part 1, 2, and 3 voice recording and integrate an AI audio evaluation service (e.g., Whisper + GPT-4o Audio).
3. **Payment Gateway Integration:** Connect Stripe or local payment gateways to activate subscription tier gating.
4. **Exportable PDF Reports:** Allow teachers to download branded student diagnostic cards to share with parents or school administration.
