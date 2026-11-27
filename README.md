# LabelGuard — Medical Device Labeling Compliance Platform

> **Core Principle:** **Deterministic rules decide. AI only suggests. Humans approve.**

Academic Major Project — CSE Data Science, AITR Indore (Tata Elxsi TELIPORT S4 Case Study 4: *"End-to-End Medical Device Labeling Automation Management"*).

> **Accuracy Disclaimer:** All bundled regulation rules, clauses, and sample products/labels are **illustrative for an academic prototype**. **Verify against the official regulation text before real-world use.**

---

## 1. Architecture Overview (5 Layers)

```mermaid
flowchart TD
    subgraph L1["1. Inputs"]
        U["PDF / PNG / JPG Label Artwork"]
        CSV["AccessGUDID-shaped Product CSV"]
        YAML["Versioned YAML Rules (28 rules)"]
    end

    subgraph L2["2. Processing & Extraction"]
        PDF["PyMuPDF 300 DPI Renderer"]
        OCR["OpenCV Preprocess + Tesseract OCR"]
        BC["pyzbar Barcode + GS1 AI Parser"]
        SYM["OpenCV ISO 15223-1 Symbol Matcher"]
    end

    subgraph L3["3. Core Engines"]
        RE["Deterministic Rules Engine (10 Operators, No AI/eval)"]
        DIFF["Artwork Diff (ORB/SSIM Redline + Text/Barcode/Layout)"]
        IMP["NetworkX Impact Graph (Product -> Label -> Market -> Lang)"]
        AI["Bounded AI Assist (LangChain + OpenAI + Guardrails + Fallback)"]
    end

    subgraph L4["4. Traceability & Governance"]
        WF["Workflow State Machine (Draft -> Review -> Approved -> Released)"]
        RBAC["JWT + RBAC (Admin / Reviewer / Viewer)"]
        AUD["SHA-256 Hash-Chained Audit Log (PostgreSQL Advisory Lock)"]
    end

    subgraph L5["5. Outputs"]
        UI["Dark Teal Command Center React SPA (+ Light Mode)"]
        REP["ReportLab PDF & CSV Compliance Exports"]
        EVAL["Ground-Truth Precision / Recall / F1 Evaluation"]
    end

    U --> PDF --> OCR & BC & SYM
    CSV --> RE & IMP
    YAML --> RE
    OCR & BC & SYM --> RE & DIFF
    RE --> WF & AI
    WF & RBAC & RE & DIFF & IMP & AI --> AUD
    RE & DIFF & IMP & AI & WF & AUD --> UI & REP & EVAL
```

---

## 2. Quick Start (`docker compose up`)

### Prerequisites
- Docker & Docker Compose v2 (`docker compose`)
- Optional: OpenAI API key in `.env` (`OPENAI_API_KEY=...`). If omitted, AI Assist runs cleanly in **template fallback mode** (`"Suggestion (template, AI unavailable)"`).

### Run End-to-End
```bash
cp .env.example .env
docker compose up --build
```

Services started:
- **Frontend SPA (Nginx):** `http://localhost:3000`
- **Backend API & OpenAPI Docs:** `http://localhost:8000` (`http://localhost:8000/docs`)
- **PostgreSQL 16 + pgvector:** `localhost:5432`
- **Redis 7:** `localhost:6379`

On first start, the backend automatically runs `alembic upgrade head` and `python -m app.seed.seed` to populate:
- 3 dev users, 4 markets (`US`, `EU`, `IN`, `UK`), 5 languages (`en`, `de`, `fr`, `es`, `hi`)
- 28 versioned YAML regulation rules across 5 rule files
- 9 synthetic AccessGUDID-shaped products and 22 generated synthetic label artworks (including `v1.0` / `v1.1` pairs and seeded errors)

### Dev Login Credentials
| Role | Email | Password |
|---|---|---|
| Admin | `admin@labelguard.dev` | `LabelGuard2026!` |
| Reviewer | `reviewer@labelguard.dev` | `LabelGuard2026!` |
| Viewer | `viewer@labelguard.dev` | `LabelGuard2026!` |

---

## 3. Viva Demo Script (Step-by-Step)

1. **Login & Dashboard (`http://localhost:3000`):**
   - Sign in as **Reviewer** (`reviewer@labelguard.dev` / `LabelGuard2026!`) or click the quick-login button.
   - Observe *"Every label, traced to a rule"*, KPI cards, severity/category/trend Recharts graphs, and market/product filters.
   - Toggle **Light / Dark** in the top bar to verify CSS-variable theming.
2. **Label Review (3-Column Workspace):**
   - Open `StapleX Pro 60 (US/EN) v1.0` from *"Needs My Action"*.
   - Click bounding boxes on the left `ArtworkViewer` (zoom/pan) and navigate findings with `J` / `K`.
   - Expand **"Why am I seeing this?"** on `UDI-GS1-CHK-01` to inspect deterministic evidence (`actual: 4` vs `expected: 6`).
   - Observe the blue-tinted AI box labeled **"Suggestion"** (or **"Suggestion (template, AI unavailable)"** without an API key) stating *"Suggestion: nothing changes until a person approves."* Click **Approve** or press `A`.
3. **Upload & Live Pipeline:**
   - Click **UPLOAD LABEL**, upload a PNG/PDF label, watch extraction polling + deterministic rule findings appear with Rule IDs.
4. **Artwork Redline View:**
   - Open **Artwork Redline**, compare `StapleX Pro 60 (US/EN) v1.0` vs `v1.1` in **Side-by-side** and **Overlay slider** modes, toggle Text/Barcode/Layout layers, and click **Plain-English Summary**.
5. **Change Impact Analysis:**
   - Open **Change Impact**, select `StapleX Pro 60 (Synthetic)` + `Manufacturer Address`, click **Analyze Impact**, inspect the `Product → Label → Market → Language` graph, and trigger **Re-check All Affected**.
6. **Approval Workflow & RBAC:**
   - Open **Approval Workflow**, transition a `Review` label (`Approve` / `Reject to Draft` / `Escalate to Admin`).
   - Switch the top-bar **Demo Role** to **Viewer**: observe Approve/Reject/Escalate buttons disappear/disable and API mutations return `403 Forbidden`.
7. **Tamper-Evident Audit Log:**
   - Switch to **Admin**, open **Audit Log**, click **Verify Chain** (green intact banner).
   - Click **Simulate Tamper (Demo)**, then verify the red **TAMPER DETECTED at seq #...** banner flags the exact broken sequence number.
8. **Reports & Evaluation:**
   - Open **Reports** and download Findings PDF, Findings CSV, Compliance Summary PDF, and Audit CSV.
   - Open **Evaluation** to review ground-truth Precision, Recall, F1, and time-saved vs manual QA (`18.0m → 6.5m`).
9. **Rules Library (Admin):**
   - Open **Rules Library**, inspect the accuracy disclaimer banner, view YAML definitions, and toggle rule activation.

---

## 4. Local Development & Tests

```bash
# Backend unit & integration tests
cd backend
pytest -v

# Frontend type-check, build, and Vitest suite
cd frontend
npm run build
npm test
```

### Screenshots Placeholders
- `[Screenshot: Dashboard — Dark Teal Command Center]`
- `[Screenshot: Label Review — 3-Column Artwork, Fields & AI Suggestion]`
- `[Screenshot: Artwork Redline — SSIM Slider & Change Summary]`
- `[Screenshot: Audit Log — SHA-256 Chain Verification & Tamper Detection]`

---

## 5. Rule Library Notes, Limitations & Assumptions

### Rule Library Notes
Rules live in `backend/app/rules/*.yaml` (`fda_21cfr801.yaml`, `eu_mdr_2017_745.yaml`, `iso_15223_1.yaml`, `udi_common.yaml`, `language_market.yaml`). All rule operators (`field_present`, `field_matches_regex`, `field_equals_master_data`, `symbol_present`, `date_valid`, `date_order`, `language_required_for_market`, `udi_check_digit_valid`, `text_contains_any`, `barcode_matches_text`) are declarative with zero `eval()` and zero AI.

### Database Hardening Note (Audit Log Immutability)
In production deployments, create a dedicated non-owner app DB role and revoke `UPDATE` and `DELETE` on `audit_logs`:
```sql
REVOKE UPDATE, DELETE ON audit_logs FROM labelguard_app;
```
In development mode (`APP_ENV=development`), `UPDATE` remains permitted for the Admin-only `POST /api/v1/audit/simulate-tamper` viva demonstration.

### Known Limitations
- **OCR Accuracy:** Tesseract accuracy degrades on low-DPI, skewed, or heavily stylized scans; native `tesseract-ocr` and `libzbar0` binaries are installed inside the Docker image.
- **Symbol Detection:** Template matching covers the 9 bundled programmatic ISO 15223-1 style icons (`STERILE`, `SINGLE_USE`, `CONSULT_IFU`, `MANUFACTURER`, `MFG_DATE`, `USE_BY`, `LOT`, `REF`, `MD`); low-confidence matches (`0.56–0.72`) are flagged for human review. PyTorch is not required and omitted to keep container builds lean.
- **Evaluation Baseline:** Time-saved metrics (`18.0 min` manual vs `6.5 min` assisted) reflect a documented academic baseline assumption rather than a clinical time-motion study.

### Assumptions
- Synthetic products (`sample_products.csv`) and all 22 generated label artworks are synthetic academic fixtures.
- `LabelVersion.state == "Released"` enforces API-level immutability (`409 Conflict` on re-validation, finding updates, or further state transitions).
- Rule version updates store prior YAML snapshots under `previous_versions` inside `RegulationRule.yaml_body` while keeping `RegulationRule.rule_id` unique.
- Top-bar Demo Role switching authenticates against `POST /api/v1/auth/login` with the corresponding seeded account so full JWT RBAC remains enforced end to end.
