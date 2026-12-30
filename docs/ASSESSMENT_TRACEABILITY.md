# Assessment traceability matrix — Secure Helpdesk Ticket System

**Basis:** User-supplied eight-page *Software Engineering & Agile* assessment brief (second upload), including the 80–100% Outstanding rubric, and the source archive `secure-helpdesk-system-main.zip`.

**Purpose:** Track what the brief actually requires; the evidence present in the original code; the remaining work; and the testable proof needed before making an 80%+ claim. This document is a planning/checking artefact, **not** proof that any unexecuted test passes.

**Assumptions deliberately not made:** No fixed feature count, database-table minimum, diagram type other than the conditional ERD, named application scenario, test coverage percentage, specific Agile framework, organisation type, or number of academic references is specified by this brief. It references a separate "requirements and guidelines section above" that is not visible in the supplied file. No such additional specification has been provided.

## Status legend

- **Existing / unverified:** relevant implementation or documentary material exists; correct operation/quality still needs testing.
- **Partial / needs improvement:** there is an identifiable gap between existing evidence and the Outstanding rubric.
- **Missing:** required report/artefact/evidence is not present in the supplied ZIP.
- **Decision needed:** a permitted choice has not yet been confirmed.

## Task 1 — Web Development Project (60%)

| ID | Requirement / 80–100% rubric connection | Evidence in supplied project | Current assessment | Completion / acceptance evidence |
|---|---|---|---|---|
| T1-01 | Build and test a web application using **Python**, an appropriate framework, IDE, DBMS and an Agile approach (brief, Task 1). | `app.py` (Flask), `requirements.txt`, `models.py` (SQLAlchemy), `.github/workflows/tests.yml`, `tests/`. IDE selected by student: VS Code. | Existing / unverified | Record software stack and rationale; establish reproducible local setup and a successful running app; document actual Agile work. |
| T1-02 | Application executes and meets/surpasses **all applicable requirements and guidelines** (Outstanding rubric). | `routes/auth.py`, `routes/admin.py`, `routes/user.py`, `routes/main.py`; HTML templates. | Partial / needs improvement | Define the chosen app scope as explicit user stories and acceptance criteria; test each. Do not claim an unseen functional specification was satisfied. |
| T1-03 | **SOLID principles** applied where relevant (Outstanding rubric). | Blueprints in `routes/`, forms in `forms.py`, security utilities. | Partial / needs improvement | Explain and demonstrate suitable responsibilities/abstractions, including testable service-layer extraction where warranted; avoid contrived interfaces. Document before/after design. |
| T1-04 | **Refactor to eliminate duplication** (Outstanding rubric). | Repeated ticket create/update/comment/DB error handling between `routes/admin.py` and `routes/user.py`. | Partial / needs improvement | Consolidate duplicated logic without weakening role/ownership checks; show focused before/after diff and regression tests. |
| T1-05 | **Usability considered** (Outstanding rubric) and well-presented screens (academic conventions). | Bootstrap/Jinja templates in `templates/`, `flash()` messages and error pages. | Existing / unverified | Walk through user/admin journeys, capture annotated screenshots, assess feedback, navigation, accessible labels and mobile readability; fix documented issues. |
| T1-06 | **All relevant data validated to high standard** (Outstanding rubric). | WTForms validators in `forms.py`; some manual validation in `routes/user.py` and `routes/admin.py`; validation tests. | Partial / needs improvement | Cover invalid input, forged requests, missing/invalid category IDs, field lengths, allowed statuses, role changes and boundary cases. Ensure user ticket creation cannot set admin-controlled status. |
| T1-07 | **Model error logging** (Outstanding rubric). | `utils/logging_config.py`; HTTP and DB exception logging in `app.py`/routes. | Existing / unverified | Exercise failure scenarios, verify meaningful log records while avoiding secret/PII leakage; show evidence of logging and safe user-facing errors. |
| T1-08 | **Correct data storage and retrieval** (Outstanding rubric). | Relational SQLAlchemy models `User`, `Ticket`, `Category`, `Comment` in `models.py`, plus migrations. | Existing / unverified | Verify create/read/update/delete, foreign keys, ownership and persistence; test against intended dev/deployment DBs. No execution claim until tests run. |
| T1-09 | **Build and test** the app (Task 1). | 53 functions named `test_*` across `tests/test_*.py`; `pytest.ini`, GitHub Actions workflow. | Existing / unverified | Run test suite in an installed environment, record exact passing/failing counts and coverage if collected; add regression tests for newly found defects. The provided README incorrectly still says 40 tests. |
| T1-10 | **Problem statement, scope, summary and dependencies** in report (Task 1A). | General feature and dependency descriptions in `README.md`. | Partial / needs improvement | Write an assessment-specific problem statement, user groups, in/out-of-scope features, dependency/technology justification and trace features to tests. |
| T1-11 | **Design documents** in report; **ERD required if ≥2 tables are related** (Task 1A). | Related entities can be derived from `models.py`; no dedicated ERD/design diagram found in ZIP. | Missing | Produce accurate ERD showing four existing entities, relevant attributes, cardinalities and foreign keys; add appropriate architecture/design document(s). |
| T1-12 | **Instructions to run application**, possibly README (Task 1A). | `README.md`, `RENDER_DEPLOYMENT.md`, `.env.example`. | Existing / unverified | Follow instructions on a clean machine/environment; correct outdated paths and test counts; exclude secrets and local runtime artefacts. |
| T1-13 | **Annotated screenshots of running application** (Task 1A). | Templates and documentation describing possible screenshot evidence; no actual annotated screenshots found in ZIP. | Missing | Capture real, current app screens and annotate key behaviours/validation and user journeys; identify each figure in report/manual. |
| T1-14 | **User manual of key features** (Task 1A). | Feature descriptions in README, not a complete end-user manual. | Partial / needs improvement | Create role-specific step-by-step instructions and screenshots for login, ticket workflows, comments, categorisation and admin actions. |
| T1-15 | Source code submission: **either** repository URL **or** ZIP with all artefacts including database (Task 1B). | Source ZIP available; `README.md` includes generic GitHub instructions. | Decision needed | User selects final submission option and verifies link or ZIP is complete. User alone performs Git staging/commits/pushes. |
| T1-16 | **Running public-cloud-hosted application** (Task 1B). | `render.yaml`, `Dockerfile`, `RENDER_DEPLOYMENT.md`. | Missing proof | Deploy on chosen platform and verify a public URL, live user/admin flows, persistence, HTTPS and startup logs. Config is not evidence of live deployment. |

### Project functionality observed — candidate baseline, not a lecturer-prescribed feature list

- Role-specific user/admin registration and sign-in: `routes/auth.py`.
- Users manage their own tickets; administrators manage tickets through an admin dashboard: `routes/user.py`, `routes/admin.py`.
- Tickets have title, description, status, owner, category and creation timestamp: `models.py`.
- Users/admins add comments and filter by category: route modules and templates.
- App includes basic validation, access control, CSRF, response headers and error logging: `forms.py`, `utils/security.py`, `app.py`.

**Proposed acceptance criteria to agree before implementation:** normal users cannot create tickets in a privileged status; only owners can modify their tickets; admins can manage allowed statuses; invalid categories and missing entities produce controlled errors; operations persist correctly; normal and failing paths are tested. These are development decisions to support the rubric, not additional rules claimed to come from the brief.

## Task 2 — Web Application Development / Agile elements (10%)

| ID | Brief / Outstanding expectation | Current evidence | Status | Completion / acceptance evidence |
|---|---|---|---|---|
| T2-01 | Explain **three different** elements of an Agile framework; for each, what it does, how used or could have been used, and evidence where possible (Task 2). | No sprint/backlog/retrospective artefacts found in supplied ZIP. | Missing | Select one coherent Agile approach, identify exactly three elements and explain each using this project; explicitly distinguish actual work from hypothetical use. |
| T2-02 | Outstanding descriptor: outstanding explanations of all three elements with a set of relevant **supporting artefacts**. | CI workflow exists but is not by itself proof of an Agile framework. | Missing | Keep dated, genuine artefacts for new iterations: for example, prioritised backlog, iteration plan and review/retrospective. These are suggestions, not mandatory named artefacts. |
| T2-03 | Brief description of project/artefacts and identify source-code submission option. | General README available. | Partial / decision needed | Summarise final implemented app and artefacts; state actual GitHub or ZIP option chosen. |

## Task 3 — Agile Overview (20%)

| ID | Brief / Outstanding expectation | Current evidence | Status | Completion / acceptance evidence |
|---|---|---|---|---|
| T3-01 | Choose one Agile framework relevant to **you and your organisation**, justify selection using relevant project/team/measurement/automation factors. | No organisational context or chosen framework supplied. | Decision needed | Confirm organisational context and framework; justify with source-supported constraints and the actual project context. |
| T3-02 | **Compare, contrast and critically evaluate** chosen framework versus **two other Agile frameworks** and relevant Agile principles. | No evaluation in ZIP. | Missing | Analytical comparison of trade-offs, limitations, project suitability and evidence, not merely three descriptions; scholarly Harvard citations. |
| T3-03 | **Propose an improvement** to chosen approach benefiting organisation and suggest **implementation**. | No proposal in ZIP. | Missing | Identify a real or carefully-labelled scenario problem, justified improvement, implementation steps, and measurable effects; link to comparison and organisational context. |

## Academic conventions (10%) — cross-cutting

| ID | Brief / Outstanding expectation | Current evidence | Status | Completion / acceptance evidence |
|---|---|---|---|---|
| AC-01 | Programming conventions (names, formatting, indentation, comments). | Existing Python code and templates. | Existing / unverified | Review consistency and readability; document code quality checks and avoid cosmetic churn without purpose. |
| AC-02 | Well-presented screens/messages, spelling and grammar. | Existing templates and flash/error messages. | Existing / unverified | Manual review of every core user journey and major error state; annotated evidence. |
| AC-03 | Professional, well-structured supporting report and diagrams; strength of argument. | Technical Markdown documents, not a full assessment report. | Missing | Use clear headings aligned to Tasks 1–3, critical reasoning, readable diagrams/tables and coherent evidence references. |
| AC-04 | Completed **cover sheet** incl. word count; **table of contents**; **bibliography** with Harvard/Cite Them Right where appropriate. | Not in project ZIP. | Missing | Complete institution cover sheet, contents and correctly formatted citations/reference list. Latest brief refers to Appendix A but contains only partial final-page fields. |
| AC-05 | **3,000 words ±10%** = 2,700–3,300; citations in text count, title/contents/reference list/appendices and appropriately used tables excluded per brief. | No finished report. | Missing | Verify actual counted words using institutional rules before submission; do not move substantive argument into appendices solely to avoid the limit. |
| AC-06 | Outstanding: all required output/documentation elements and consistently accurate academic conventions. | Existing technical docs, not a complete graded submission. | Missing | Final independent audit of code, app screens, report, references, screenshots, deployed URL and submission artefacts. |

## Prioritised development queue (not yet implemented)

1. **P0 — Create baseline evidence:** Open project locally, install dependencies, capture application launch and `pytest -q` results; log failures instead of assuming tests pass.
2. **P0 — Close security/permission gap:** `routes/user.py` user ticket creation currently sets `status=form.status.data`; server should enforce allowed user-created status and add regression tests.
3. **P0 — Validate category IDs and update actions:** dashboard routes (`routes/admin.py`, `routes/user.py`) assign category IDs directly without explicit existence validation; add deterministic tests for bad/missing IDs.
4. **P1 — Refactor duplicated ticket operations:** shared services/helpers while preserving access-control checks, with regression tests and before/after rationale (SOLID and refactoring rubric).
5. **P1 — Verify production configuration/error logging:** ensure production never uses placeholder `SECRET_KEY`; test log outcomes and avoid exposing sensitive data.
6. **P1 — Refresh user experience:** evidence-led validation messages, consistency, usability and accessible interaction; test relevant flows.
7. **P1 — Assemble report evidence:** problem/scope, requirements with acceptance tests, design/ERD, annotated screenshots, user manual, reliable README.
8. **P1 — Document actual Agile work:** choose framework/three elements; collect dated, real artefacts during changes; do not recreate fictional sprint history.
9. **P1 — Deploy and verify:** public URL plus end-to-end demonstration and test results.
10. **P1 — Academic report:** critical comparison against two other Agile frameworks, organisation-specific improvement and implementation proposal, Harvard citations, word-count check, cover sheet and contents.

## Baseline audit notes

- Source files inspected: `app.py`, `config.py`, `forms.py`, `models.py`, `routes/user.py`, `routes/admin.py`, `README.md`, `render.yaml`, `tests/test_tickets.py`, `tests/test_validation.py` and archive listing.
- There are **53 `def test_*` functions** in seven `tests/test_*.py` files; README says 40. This is a source count, not 53 passing tests.
- `forms.py` provides a shared `TicketForm` with permitted statuses. `routes/user.py` uses `form.status.data` when creating user tickets, despite a comment elsewhere saying users cannot change statuses on updates. The exact risk must be verified with a regression test.
- The source includes role-based access checks and logging; no successful test-run or browser/deployment evidence is included in the archive.
- There is no `.git` directory in the supplied ZIP; commit history is not evidenced by the ZIP. Any real Git status/history must be checked locally in the user's repository.
- The original assignment's prior-reuse permission was **reported by the student as confirmed with their instructor**; no need for this mapping to impose a new reuse approval requirement.
- No actual code changes were made during this step.

## Definition of 'ready for submission' (quality gate, not a grade guarantee)

- All explicit deliverables are present and can be opened or demonstrated.
- For each Task 1 functional acceptance criterion, there is a repeatable test or documented manual demonstration with results.
- No critical known permission/validation defects remain; database, logs and public deployment work in verified tests.
- SOLID/refactoring/usability evidence is specific to the final code, not generic principles.
- Task 2 has three clearly explained elements with authentic supporting artefacts where used.
- Task 3 contains a critical three-framework evaluation and implementable organisation-relevant recommendation.
- The report is within the word limit, uses correct referencing, and includes the specified cover sheet, contents and bibliography.
- **80%+ is a target:** only the university marker can determine the final grade.
