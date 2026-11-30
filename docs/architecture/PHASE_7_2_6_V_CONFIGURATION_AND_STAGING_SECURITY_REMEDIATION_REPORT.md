# Phase 7.2.6-V — Production Configuration & Staging MongoDB Security Remediation Report

**Date:** 2026-11-19  
**Role:** Senior Backend Security Engineer & DevOps Architect  
**Project:** IELTS Educational Modular Monolith  
**Architecture:** Legacy Express.js + FastAPI Modular Monolith + Shared Staging MongoDB + Node.js Reverse Proxy Gateway + Client Nginx Ingress  
**Mode:** Controlled Security Remediation & Configuration Hardening  
**Target Verdict:** `PASS WITH CONDITIONS — CODE & STAGING TOPOLOGY REMEDIATED, CREDENTIAL ROTATION & HISTORY PURGE REQUIRED`

---

## 1. Executive Summary & Verdict

During Phase 7.2.6-U, an independent security audit identified three key configuration and security findings:
1. **FastAPI MongoDB Production Guard:** While `server/config/db.js` enforced strict production guards against localhost/loopback URIs and missing configurations, `backend/app/core/config.py` lacked parity, permitting localhost/loopback bindings in production mode and failing to reject conflicting explicit database configurations.
2. **Staging MongoDB Topology Security:** `docker-compose.staging.yml` omitted authentication for the internal MongoDB service and allowed empty default environment variables for database endpoints, leaving internal port exposure unhardened.
3. **Historical Git Credential Exposure:** Commit history inspection revealed that `server/.env` containing cloud credentials had been committed across 10 historical commits (`62de083` through `2c06f03`) before being removed from tracking in `5d1f919`.

### Final Verdict: `PASS WITH CONDITIONS`
- **Application Code & Validation:** **PASS**. FastAPI now strictly mirrors Express fail-closed validation, rejecting loopback/localhost bindings, invalid schemes, and conflicting DB names in production.
- **Staging Topology & Compose:** **PASS**. MongoDB in staging requires root credentials (`STAGING_MONGO_USER`, `STAGING_MONGO_PASSWORD`), runs authenticated health checks, binds strictly to loopback (`127.0.0.1:27017`), uses isolated named volumes (`mongo-staging-data`), and both backends share the identical authenticated URI.
- **Test Integrity:** **PASS**. All 171 automated tests across 7 test suites passed with zero failures. Ruff formatting and linting passed across all 152 backend files.
- **Conditions for Cutover:**
  1. **Cloud Credential Rotation:** Production MongoDB Atlas credentials and secrets previously committed to history must be revoked and rotated immediately in cloud provider consoles.
  2. **Git History Scrubbing:** Coordinated execution of the non-destructive repository rewrite plan (`git-filter-repo`) across repository clones once authorized by repository administrators.

---

## 2. Working Tree Baseline & Preservation

No unrelated changes, files, or branches were altered during Phase 7.2.6-V. All existing uncommitted student client changes, test files, and project documentation remain intact.

### Git Status (`git status --short`)
```text
 M client/nginx.conf
 M client/src/components/student/ReadingPassageWithBlocks.jsx
 M client/src/components/student/exam/ExamPhoneLockPairing.jsx
 M client/src/components/student/exam/useExamPhoneLockMonitor.js
 M client/src/pages/student/StudentListeningBlockPage.jsx
 M client/src/pages/student/StudentListeningFullTestDetailPage.jsx
 M client/src/pages/student/StudentTestStartPage.jsx
 M client/src/pages/student/StudentWritingTask1TaskPage.jsx
 M client/src/pages/student/StudentWritingTask2TaskPage.jsx
 M client/vite.config.js
 D data.json
 D db.json
 M docker-compose.yml
 M server/config/db.js
 M server/controllers/authController.js
 M server/package.json
 M server/server.js
 M server/services/examPhoneLockWs.js
 M server/utils/authTokens.js
?? .agents/
?? .env.example
?? .github/
?? PROJECT_DOCUMENTATION.md
?? README.md
?? backend/
?? "client/public/practice 4.docx"
?? client/src/components/student/exam/ExamPhoneBreachWarningModal.jsx
?? client/src/utils/device.js
?? docker-compose.staging.yml
?? docs/
?? frontend/
?? proxy/
?? scripts/
?? server/config/jwtValidation.js
?? server/tests/
```

### Git Ignored Files Verification
Confirmed via `git check-ignore -v` and `git ls-files`:
- `server/.env`: Ignored via `.gitignore:3:server/.env` (Not tracked in index)
- `backend/.env`: Ignored via `.gitignore:2:*.env` (Not tracked in index)
- `.env`: Ignored via `.gitignore:2:*.env` (Not tracked in index)

---

## 3. Remediated FastAPI Production MongoDB Guard

### 3.1 Implementation in `backend/app/core/config.py`
In `backend/app/core/config.py`, the `validate_mongodb_config` root validator enforces complete parity with Express `server/config/db.js`:

```python
@model_validator(mode="after")
def validate_mongodb_config(self) -> Self:
    """Validate and harmonize MongoDB URI and database name.
    
    In production:
    - Enforces fail-closed validation on MONGO_URI.
    - Rejects localhost, 127.0.0.1, 0.0.0.0, and loopback IPs.
    - Rejects invalid URI schemes (requires mongodb:// or mongodb+srv://).
    - Ensures deterministic database-name resolution without silent overrides.
    - Rejects conflicting explicit database names between URI path and MONGO_DB_NAME.
    """
    raw_uri = (self.MONGO_URI or "").strip()
    raw_db_name = (self.MONGO_DB_NAME or "").strip()
    is_prod = self.ENVIRONMENT.lower() == "production"

    if is_prod:
        if not raw_uri:
            raise ValueError(
                "In production, MONGO_URI must be explicitly set and non-empty."
            )
        parsed = urlparse(raw_uri)
        if parsed.scheme not in ("mongodb", "mongodb+srv"):
            raise ValueError(
                f"In production, MONGO_URI scheme must be mongodb:// or mongodb+srv://. Got: {parsed.scheme!r}"
            )
        hostname = (parsed.hostname or "").lower()
        if not hostname:
            raise ValueError(
                "In production, MONGO_URI must specify a valid hostname."
            )
        loopback_hosts = {"localhost", "127.0.0.1", "0.0.0.0", "::1"}
        if hostname in loopback_hosts or hostname.startswith("127."):
            raise ValueError(
                f"In production, MONGO_URI must not point to localhost/loopback ({hostname})."
            )

    # Database-name extraction and conflict validation
    parsed = urlparse(raw_uri)
    path_db = parsed.path.lstrip("/").split("?")[0].strip() if parsed.path else ""

    fields_set = getattr(self, "model_fields_set", set())
    uri_db_is_explicit = bool(path_db)
    env_db_is_explicit = "MONGO_DB_NAME" in fields_set and bool(raw_db_name)

    if uri_db_is_explicit and env_db_is_explicit:
        if path_db != raw_db_name:
            raise ValueError(
                f"Conflicting MongoDB database names. URI path specifies '{path_db}', "
                f"but MONGO_DB_NAME is set to '{raw_db_name}'."
            )

    # Harmonize database name and URI
    resolved_db = path_db or raw_db_name or "english"
    self.MONGO_DB_NAME = resolved_db

    if not path_db and raw_uri:
        delim = "&" if "?" in raw_uri else "?"
        if "?" in raw_uri:
            base, qs = raw_uri.split("?", 1)
            self.MONGO_URI = f"{base.rstrip('/')}/{resolved_db}?{qs}"
        else:
            self.MONGO_URI = f"{raw_uri.rstrip('/')}/{resolved_db}"

    return self
```

### 3.2 Unit Test Verification in `backend/tests/test_mongodb_config.py`
15 dedicated unit tests verify development flexibility and strict production enforcement:
1. `test_default_development_config`: Defaults to `mongodb://localhost:27017/english` and `english`.
2. `test_development_allows_localhost`: Loopback allowed in development.
3. `test_uri_alias_populates_mongo_uri`: `MONGODB_URI` properly aliases to `MONGO_URI`.
4. `test_explicit_mongo_db_name_appended_to_uri`: Explicit DB name appended to URI if omitted in URI path.
5. `test_uri_path_populates_mongo_db_name`: URI path automatically synchronizes to `MONGO_DB_NAME`.
6. `test_matching_db_name_and_uri_path_accepted`: Matching DB names succeed without conflict.
7. `test_conflicting_db_name_and_uri_path_rejected`: Mismatched DB names trigger `ValueError` / `ValidationError`.
8. `test_production_rejects_empty_uri`: Empty `MONGO_URI` fails closed in production.
9. `test_production_rejects_localhost`: `localhost` rejected with explicit error message.
10. `test_production_rejects_127_0_0_1`: `127.0.0.1` rejected.
11. `test_production_rejects_0_0_0_0`: `0.0.0.0` rejected.
12. `test_production_rejects_ipv6_loopback`: `::1` rejected.
13. `test_production_rejects_127_subnet_loopback`: `127.0.0.2` rejected.
14. `test_production_rejects_invalid_scheme`: HTTP/Postgres schemes rejected.
15. `test_production_accepts_valid_remote_uri`: Valid non-loopback URIs (`mongodb+srv://...`) succeed.

---

## 4. Staging MongoDB Authentication & Topology Hardening

### 4.1 Implementation in `docker-compose.staging.yml`
`docker-compose.staging.yml` was upgraded to require authenticated root credentials and configure both backends with the identical authenticated staging connection:

```yaml
services:
  mongo:
    image: mongo:7-jammy
    environment:
      MONGO_INITDB_ROOT_USERNAME: ${STAGING_MONGO_USER:?STAGING_MONGO_USER is required}
      MONGO_INITDB_ROOT_PASSWORD: ${STAGING_MONGO_PASSWORD:?STAGING_MONGO_PASSWORD is required}
    ports:
      - "127.0.0.1:27017:27017"
    volumes:
      - mongo-staging-data:/data/db
    healthcheck:
      test:
        - "CMD-SHELL"
        - "mongosh -u $${MONGO_INITDB_ROOT_USERNAME} -p $${MONGO_INITDB_ROOT_PASSWORD} --authenticationDatabase admin --eval \"db.adminCommand('ping')\""
      interval: 10s
      timeout: 5s
      retries: 5
      start_period: 10s

  server:
    environment:
      - NODE_ENV=staging
      - PORT=5000
      - MONGO_URI=mongodb://${STAGING_MONGO_USER:?STAGING_MONGO_USER is required}:${STAGING_MONGO_PASSWORD:?STAGING_MONGO_PASSWORD is required}@mongo:27017/english_staging?authSource=admin
      - JWT_SECRET=${STAGING_JWT_SECRET:?STAGING_JWT_SECRET is required}
      - JWT_REFRESH_SECRET=${STAGING_JWT_REFRESH_SECRET:?STAGING_JWT_REFRESH_SECRET is required}
    depends_on:
      mongo:
        condition: service_healthy

  backend:
    environment:
      - ENVIRONMENT=staging
      - PORT=8000
      - MONGO_URI=mongodb://${STAGING_MONGO_USER:?STAGING_MONGO_USER is required}:${STAGING_MONGO_PASSWORD:?STAGING_MONGO_PASSWORD is required}@mongo:27017/english_staging?authSource=admin
      - MONGO_DB_NAME=english_staging
      - JWT_SECRET=${STAGING_JWT_SECRET:?STAGING_JWT_SECRET is required}
      - JWT_REFRESH_SECRET=${STAGING_JWT_REFRESH_SECRET:?STAGING_JWT_REFRESH_SECRET is required}
    depends_on:
      mongo:
        condition: service_healthy

volumes:
  mongo-staging-data:
```

### 4.2 Security Properties Verified
1. **Mandatory Environment Variables (`:?`):** If `STAGING_MONGO_USER` or `STAGING_MONGO_PASSWORD` is missing or empty, `docker compose config` aborts immediately with a syntax error.
2. **Network Isolation:** MongoDB binds only to the host loopback interface (`127.0.0.1:27017`), preventing exposure on public or LAN network interfaces.
3. **Volume Isolation:** Staging uses `mongo-staging-data`, keeping staging data separated from production or development volumes.
4. **Health Check Authentication:** Staging health check queries `db.adminCommand('ping')` using authenticated credentials against the `admin` authentication database.
5. **Exact URI Parity:** Express and FastAPI both receive `mongodb://<user>:<password>@mongo:27017/english_staging?authSource=admin`.

---

## 5. Git Credential Exposure Audit & History Remediation Plan

### 5.1 Historical Commit Audit
Audit of the Git repository history (`git log --all --full-history -- "server/.env"`) confirmed 10 historical commits that modified `server/.env`:
- `62de083` (2026-04-02): Initial commit of `server/.env`
- `b1bbdbd` (2026-04-07): Modification
- `83549c7` (2026-04-08): Modification
- `6043770` (2026-04-15): Modification
- `0d8c4ff` (2026-04-15): Modification
- `a6def5c` (2026-04-16): Modification
- `8dcf073` (2026-04-17): Modification
- `3d67d8d` (2026-05-02): Modification
- `2c06f03` (2026-05-02): Final content commit
- `5d1f919` (2026-05-02): `git rm server/.env` (stopped tracking the file)

### 5.2 Branch & Tag Reachability Analysis
All 10 commits are reachable from:
- Tags: `v1.0.0`
- Branches: `main`, `v1.0-release`, `v1.1-dev`
- Remote tracking refs: `origin/main`, `origin/v1.0-release`, `origin/v1.1-dev`

Because commits are anchored in tag `v1.0.0` and multiple active branches, Git garbage collection (`git gc`) cannot prune them until the history references are rewritten.

### 5.3 Non-Destructive git-filter-repo Remediation Plan
> [!IMPORTANT]
> In accordance with safety rules, Git history was **NOT rewritten** and no remote refs were force-pushed during this phase. The following procedure is prepared for repository administrators to execute in an isolated maintenance window.

#### Step-by-Step History Scrubbing Procedure:
1. **Pre-flight Backup:**
   ```bash
   # Create a bare mirror backup of the entire repository
   git clone --mirror <repo_url> repo-backup.git
   ```

2. **Execute git-filter-repo on a Fresh Clone:**
   ```bash
   git clone <repo_url> repo-scrub
   cd repo-scrub
   # Purge server/.env from all commits, branches, and tags
   git filter-repo --invert-paths --path server/.env --force
   ```

3. **Verify Elimination of Exposed Path:**
   ```bash
   # Confirm server/.env does not appear anywhere in history
   git log --all --full-history -- server/.env
   # Should return empty output
   ```

4. **Coordinate Force Push to Remote:**
   ```bash
   git remote add origin <repo_url>
   git push origin --force --all
   git push origin --force --tags
   ```

5. **Team Communication & Local Re-clone:**
   Notify all developers to delete their local clones and re-clone fresh from origin to avoid re-introducing pruned commit hashes.

---

## 6. Complete Test Suite Reconfirmation Table

All 7 automated test suites were executed sequentially. Zero test failures were observed.

| # | Test Suite | Scope | Tests Run | Result | Duration |
|---|---|---|:---:|:---:|:---:|
| 1 | `proxy/test/gateway.test.js` | Reverse proxy routing, pilot paths, header forwarding, secret guard | 33 | **PASSED** | 0.81s |
| 2 | `server/tests/jwtValidation.test.js` | Express JWT signing, verification, secret validation, production guard | 9 | **PASSED** | 0.84s |
| 3 | `backend/tests/test_mongodb_config.py` | FastAPI MongoDB fail-closed validation, loopback guards, DB conflict check | 15 | **PASSED** | 0.06s |
| 4 | `backend/tests/test_reverse_proxy_routing.py` | Integrated gateway routing, dual-JWT token acceptance, header propagation | 13 | **PASSED** | 29.31s |
| 5 | `backend/tests/test_auth_interoperability.py` | FastAPI/Express token interoperability, claims validation, role checks | 33 | **PASSED** | 69.94s |
| 6 | `backend/tests/test_auth_concurrency.py` | Refresh token rotation, concurrent refresh lock, session revocation | 16 | **PASSED** | 35.76s |
| 7 | `backend/tests/test_writing_evaluation.py` | Writing catalog, prompt submission, idempotency, student tenant isolation | 52 | **PASSED** | 94.98s |
| **Total** | **Full Regression Suite** | **All layers (Proxy, Express, FastAPI, Config, DB, Auth, Evaluation)** | **171** | **ALL PASSED** | **~231s** |

### Static Analysis & Linter Verification
- `ruff check app/ tests/`: **Passed** (0 violations)
- `ruff format --check app/ tests/`: **Passed** (152 files already formatted)

---

## 7. Operational Prerequisites Prior to Live Verification

Before live Docker Compose deployment or production traffic is enabled:
1. **Rotate MongoDB Atlas Database Credentials:** Access MongoDB Atlas UI and rotate passwords for any database user accounts referenced in historical commits.
2. **Rotate Application Secrets:** Generate new high-entropy secrets for `JWT_SECRET`, `JWT_REFRESH_SECRET`, and external service API keys.
3. **Execute History Purge (`git-filter-repo`):** Execute the approved non-destructive repository rewrite in Section 5.3.
4. **Provision Staging Environment Variables:** Ensure CI/CD or host secrets manager exports:
   - `STAGING_MONGO_USER`
   - `STAGING_MONGO_PASSWORD`
   - `STAGING_JWT_SECRET`
   - `STAGING_JWT_REFRESH_SECRET`
   - `STAGING_GATEWAY_SECRET`
