# Secure Helpdesk System: Design Document

This document explains what the Secure Helpdesk System is for, how it is built and why. It describes the code in this repository and links to the files that support each point.

Related documents: [README](../README.md) for setup and use, [Security evidence](../SECURITY_EVIDENCE.md) for security demonstrations, and [Render deployment](../RENDER_DEPLOYMENT.md) for hosting.

| Assessment criterion | Section |
|---|---|
| Problem statement, scope and dependencies | 1, 2, 3 |
| Design documents and ERD | 3, 4 |
| SOLID principles and removal of duplication | 5 |
| Usability | 2, 10 |
| Data validation | 6 |
| Error logging | 7 |
| Correct storage and retrieval | 4, 8 |
| Building and testing | 9 |

---

## 1. Problem statement and organisational context

This project addresses a genuine IT support-ticket management problem encountered within Fujitsu. The use of this organisational context for the university assessment was approved by both Fujitsu and the university tutor.

The Secure Helpdesk System was developed for this university project to demonstrate a structured software solution for raising, tracking, updating and managing employee IT support requests. Although the underlying workplace problem is real, the publicly hosted demonstration uses fictional user accounts, support tickets and remarks to avoid exposing organisational or personal data. It is not Fujitsu's production system.

The project responds to two related needs:

- **Employees** need one structured place to report an IT problem and see what is happening to it. Without a consistent ticket record, important details, ownership and progress can be difficult to track.
- **Administrators** need to see every request in one place, record its progress and reply consistently.

The system therefore gives each request an owner, a category, a status and a history of remarks. Employees can work only with their own requests, while administrators can manage all of them.

---

## 2. Application scope and requirements

In the application, employees have the `User` role and support staff have the `Admin` role.

### Functional requirements

| ID | Requirement | User | Admin | Main implementation |
|---|---|---|---|---|
| FR1 | Register, log in and log out | Yes | Yes, but registration needs a private code | [`routes/auth.py`](../routes/auth.py) |
| FR2 | Create a ticket with a title, description and category | Yes | Yes | `create_ticket` in [`services/tickets.py`](../services/tickets.py) |
| FR3 | View tickets and their remarks | Own tickets | All tickets | [`routes/user.py`](../routes/user.py), [`routes/admin.py`](../routes/admin.py) |
| FR4 | Change a ticket's title, description or category | Own tickets | All tickets | `update_ticket` |
| FR5 | See a ticket's status | Own tickets | All tickets | [`user_dashboard.html`](../templates/user_dashboard.html), [`admin_dashboard.html`](../templates/admin_dashboard.html) |
| FR6 | Set the status to Open, In Progress or Closed | No | Yes, in any order | `update_ticket` |
| FR7 | Add remarks | Own tickets | All tickets | `add_comment` |
| FR8 | Delete a ticket after confirming | Own tickets | All tickets | `delete_ticket` |
| FR9 | Filter tickets by category on the dashboard | Yes | No on-screen control | `user_dashboard` |

### Non-functional requirements

| ID | Quality | How the design addresses it |
|---|---|---|
| NFR1 | Security | Role and ownership checks, CSRF protection, hashed passwords and security headers (section 6) |
| NFR2 | Validation | Server-side rules for submitted accounts, tickets and remarks (section 6) |
| NFR3 | Usability | Inline form errors, result messages, coloured status labels, a labelled filter and delete confirmation |
| NFR4 | Maintainability | Separate modules for routes, forms, ticket operations, data and logging (sections 3 and 5) |
| NFR5 | Logging | Single-line events that leave out exception messages (section 7) |
| NFR6 | Persistence | Relational storage with foreign keys and versioned migrations (sections 4 and 8) |
| NFR7 | Testability | Replaceable configuration and an automated test suite (section 9) |

### Outside the scope

The application has no password reset, account management screen, email notifications, file attachments, ticket assignment or text search. Section 10 covers the limitations of the features that do exist.

---

## 3. System architecture

The system is a server-rendered Flask application. Routes handle web requests, a service module handles changes to tickets, and SQLAlchemy models handle storage.

```mermaid
flowchart TB
    Browser["Browser"]

    subgraph Render[" "]
        App["app.py and config.py<br/>application factory, CSRF, headers, error pages"]
        Routes["routes/<br/>main, auth, user, admin"]
        Guards["utils/security.py<br/>role checks"]
        Forms["forms.py<br/>validation rules"]
        Service["services/tickets.py<br/>ticket operations"]
        Models["models.py<br/>SQLAlchemy models"]
        Views["templates/ and static/css/<br/>pages and styling"]
        Logs["utils/logging_config.py<br/>safe logging"]
        Setup["flask setup-db<br/>utils/db_setup.py and migrations/"]
    end

    DB[("Neon PostgreSQL")]

    Browser -->|HTTPS request to the Render web service| App
    App --> Routes
    Routes --> Guards
    Routes --> Forms
    Routes -->|ticket changes| Service
    Routes -->|queries and registration| Models
    Routes -->|render| Views
    Service --> Forms
    Service --> Models
    Service --> Logs
    App --> Logs
    Models --> DB
    Setup -->|before the app starts| DB
```

The arrows show the main dependencies, and the large box is the Render Free web service. Locally, the same application normally uses a SQLite file instead of Neon.

### Responsibilities

| Part | Responsibility |
|---|---|
| [`app.py`](../app.py) | `create_app()` builds the application, connects extensions and blueprints, sets security headers, handles error pages and defines the `flask` commands |
| [`config.py`](../config.py) | Reads settings from environment variables and selects the PostgreSQL driver |
| [`routes/main.py`](../routes/main.py) | Home page, role choice and redirection to the correct dashboard |
| [`routes/auth.py`](../routes/auth.py) | Registration, login and logout for both roles |
| [`routes/user.py`](../routes/user.py), [`routes/admin.py`](../routes/admin.py) | Read requests, check access, call the ticket service and choose the response |
| [`services/tickets.py`](../services/tickets.py) | Creates, updates and deletes tickets and adds remarks |
| [`forms.py`](../forms.py) | WTForms classes, field limits and allowed statuses |
| [`models.py`](../models.py) | Tables, relationships and database connection behaviour |
| [`utils/security.py`](../utils/security.py) | `admin_required` and `user_required` decorators |
| [`utils/logging_config.py`](../utils/logging_config.py) | Log destinations and safe formatting |
| [`utils/db_setup.py`](../utils/db_setup.py), [`migrations/`](../migrations) | Create and upgrade the database |
| [`templates/`](../templates), [`static/css/dashboard.css`](../static/css/dashboard.css) | Jinja2 pages using Bootstrap, and the Mulberry dashboard theme |

### Example: a user updates a ticket

1. Flask-WTF checks the CSRF token.
2. `@login_required` and `@user_required` check that the visitor is logged in with the `User` role.
3. `_get_own_ticket` loads the ticket and returns 403 if it belongs to someone else.
4. `update_ticket` checks every submitted field before changing any of them.
5. `_transaction` saves the change, or undoes it if the database reports an error.
6. The route shows a result message and returns to the dashboard.

### Main dependencies

| Dependency | Purpose |
|---|---|
| Flask | Web framework, chosen for a small application that needs a clear structure without a large framework |
| Flask-SQLAlchemy | Object-relational mapping, so the same models work with SQLite and PostgreSQL |
| Flask-Migrate (Alembic) | Versioned database changes |
| Flask-Login | Login sessions |
| Flask-WTF and WTForms | Form validation and CSRF protection |
| Werkzeug | Password hashing |
| psycopg2 and Gunicorn | PostgreSQL driver and production web server |
| pytest | Automated tests |

[`requirements.txt`](../requirements.txt) has the full list.

### Hosting

[`render.yaml`](../render.yaml) defines one Render Free web service in Frankfurt. It runs `flask setup-db` before starting Gunicorn. The PostgreSQL database is a separate Neon Free project in London, because files on Render's free service are temporary. The live application is at <https://helpdesk-ticket-system-kncm.onrender.com/>.

---

## 4. Entity relationship diagram

This diagram comes from [`models.py`](../models.py) and the three files in [`migrations/versions/`](../migrations/versions).

```mermaid
erDiagram
    USER ||--o{ TICKET : "owns"
    USER ||--o{ COMMENT : "writes"
    CATEGORY ||--o{ TICKET : "classifies"
    TICKET ||--o{ COMMENT : "has"

    USER {
        integer id PK
        varchar(80) username UK "not null"
        varchar(120) email UK "not null"
        text password "not null, stores a hash"
        varchar(20) role "not null"
    }

    CATEGORY {
        integer id PK
        varchar(50) name "not null"
    }

    TICKET {
        integer id PK
        varchar(100) title "not null"
        text description "not null"
        varchar(20) status "nullable"
        datetime created_at "nullable"
        integer user_id FK "not null"
        integer category_id FK "not null"
        varchar(50) created_by "nullable"
    }

    COMMENT {
        integer id PK
        text content "not null"
        datetime created_at "not null"
        integer user_id FK "not null"
        integer ticket_id FK "not null"
    }
```

### Relationships

| Relationship | Cardinality | Foreign key |
|---|---|---|
| User to Ticket | One user owns zero or many tickets; each ticket has exactly one owner | `ticket.user_id` |
| User to Comment | One user writes zero or many comments; each comment has exactly one author | `comment.user_id` |
| Category to Ticket | One category contains zero or many tickets; each ticket has exactly one category | `ticket.category_id` |
| Ticket to Comment | One ticket has zero or many comments; each comment belongs to exactly one ticket | `comment.ticket_id` |

The interface calls comments "remarks". `ticket.created_by` stores the creator's role as text (`user` or `admin`). It is not a foreign key.

### Database rules and application rules

| Rule | Database | Application |
|---|---|---|
| Required columns and primary keys | Yes | Forms also require the main fields |
| A ticket or comment must refer to existing records | Yes, by foreign keys | Categories are also checked first |
| Usernames and emails are unique | Yes, for exact matches | Also ignores upper and lower case, across both roles |
| Maximum text lengths | PostgreSQL enforces `varchar` lengths; SQLite does not | Forms and the ticket service enforce the limits that users meet |
| Role is `User` or `Admin` | No | Set by the registration route, never by the form |
| Status is Open, In Progress or Closed | No | `VALID_STATUSES` in `forms.py` |
| Default status and creation time | No | Set by SQLAlchemy defaults or the ticket service |
| Category names are unique | No | `flask setup-db` adds a default category only if its name is missing |
| Deleting a ticket deletes its comments | No cascade; the foreign key blocks deletion while comments exist | SQLAlchemy deletes the comments first (`cascade='all, delete-orphan'`) |

The allowed statuses and roles depend on the application, so a direct database edit could bypass them.

---

## 5. SOLID principles and maintainability

The code is mostly functions and modules rather than class hierarchies, so some SOLID principles apply more strongly than others.

| Principle | Evidence | Assessment |
|---|---|---|
| **Single responsibility** | Routes deal with requests and responses, [`services/tickets.py`](../services/tickets.py) with ticket changes, [`forms.py`](../forms.py) with input rules and [`utils/logging_config.py`](../utils/logging_config.py) with logging. Small helpers such as `_get_own_ticket` do one job | Strong |
| **Open/closed** | Blueprints allow a new area to be added by registering it in `create_app`. `_transaction` can wrap a new ticket operation without being changed. A new status or migration still means editing `VALID_STATUSES` or `KNOWN_SCHEMAS` | Partial |
| **Liskov substitution** | `TestingConfig` and `CSRFConfig` in [`tests/conftest.py`](../tests/conftest.py) replace `Config`, and `SafeFormatter` works wherever Python expects a `logging.Formatter` | Limited, because there is little inheritance |
| **Interface segregation** | Service functions accept only the values they need, not a whole web request or form | Limited, because there are no formal interfaces |
| **Dependency inversion** | `create_app(config_class)` receives its configuration, so tests can replace it. The ticket service still uses the SQLAlchemy session and Flask logger directly | Partial |

An abstract repository layer could separate the service from SQLAlchemy. It was not added because the project has only one storage library, so the extra layer would add code without a present benefit.

### Refactoring the ticket operations

Before commit `f97aab1`, the user and admin route files each contained their own code to create, update, delete and comment on tickets. Each file repeated the same validation, saving, error handling and logging.

That commit moved the shared work into `services/tickets.py`:

| Measure | Before | After refactoring | Current code |
|---|---|---|---|
| Lines in the two route files | 426 | 245 | 254 |
| Lines in the shared service | 0 | 109 | 112 |
| Ticket save-and-undo blocks | 8 | 1 (`_transaction`) | 1 |
| Length of `user_dashboard` | 159 lines | Not listed | 31 lines |
| Length of `admin_dashboard` | 161 lines | Not listed | 42 lines |

The route files grew slightly afterwards because the category filter was improved.

This change has three practical benefits:

- **Less duplication:** a change to a ticket rule or to error handling is made once and applies to both roles.
- **Clearer permissions:** access checks stay in the routes. The service's opening comment states that callers must check permissions first.
- **Easier testing:** [`tests/test_ticket_service.py`](../tests/test_ticket_service.py) calls the service without making web requests.

`update_ticket` also collects valid changes before applying them, so one invalid field cannot leave a ticket partly updated. `test_rejected_update_never_touches_the_ticket` checks this.

### Remaining duplication

- User and admin registration in `routes/auth.py` follow similar steps.
- The page templates repeat their basic HTML instead of sharing a base template.
- `templates/update_ticket.html` is no longer used, and `init_categories.py` has been replaced by `flask setup-db`.

---

## 6. Validation, security and authorisation

### Validation

All of these rules are checked on the server. Browser limits, such as `maxlength` on remarks, are only a convenience.

| Data | Rule |
|---|---|
| Username | 3 to 80 characters after trimming; unique regardless of case |
| Email | Valid format, up to 120 characters; unique regardless of case |
| Password | At least 8 characters, with an uppercase letter, a lowercase letter, a digit and a special character |
| Ticket title | 3 to 100 characters after trimming |
| Ticket description | At least 10 characters after trimming |
| Category | Must match an existing category |
| Status | Must be one of the three allowed values; only admins can set it |
| Remark | 1 to 1,000 characters |

Validation happens in two places. WTForms classes check registration, new tickets and remarks. `update_ticket` checks ticket edits, because the dashboards can submit only some of the fields. A field that is not submitted stays the same, but a blank title or description is rejected without changing the stored ticket. Both use the same limits and status list from [`forms.py`](../forms.py).

[`tests/test_validation.py`](../tests/test_validation.py) covers invalid values, limits, missing records and forged fields.

### Access control

| Page | Allowed | Logged-out visitor | Wrong role |
|---|---|---|---|
| `/user/dashboard`, `/user/create_ticket` | `User` | Redirected to the home page | 403 |
| `/admin/dashboard`, `/admin/create_ticket` | `Admin` | Redirected to the home page | 403 |

Access to a ticket is protected at several points:

- **Viewing:** the user dashboard requests only tickets whose `user_id` matches the logged-in user.
- **Updating and deleting:** `_get_own_ticket` returns 403 for another user's ticket.
- **Remarks:** a remark on another user's ticket is refused with a message and is not saved.
- **Status:** the user routes never pass a submitted status to the service, so a forged field has no effect.

[`tests/test_access.py`](../tests/test_access.py) checks these rules for owners, other users, admins and logged-out visitors. `test_user_submitting_only_a_status_changes_nothing` and `test_user_status_change_is_ignored` cover forged statuses.

### Other protections

- **CSRF:** `CSRFProtect` rejects any POST without a valid token with 400.
- **Passwords:** Werkzeug stores a salted scrypt hash, not the password.
- **Admin registration:** requires `ADMIN_REGISTRATION_CODE`, and is disabled if no code is set.
- **Sessions:** cookies are hidden from JavaScript and use `SameSite=Lax`. The Render configuration also limits them to HTTPS.
- **Headers:** every response includes a content security policy that blocks inline scripts, and headers that prevent the site from being shown inside another page.

[`SECURITY_EVIDENCE.md`](../SECURITY_EVIDENCE.md) explains how to demonstrate these controls.

---

## 7. Logging and error handling

`configure_logging` sends events to the console and to `helpdesk.log`. The file is replaced at 1 MB and five older files are kept. If the file cannot be opened, the application continues with the console only.

Labels such as `[AUTH]`, `[TICKET]`, `[SECURITY]`, `[VALIDATION]` and `[DB]` show the type of event.

### Safe logging

Exception messages can contain submitted data, so `describe_error` records only the error type, database error code and code location. `SafeFormatter` applies the same rule to unexpected errors and escapes control characters, so submitted text cannot create a false log entry. SQLAlchemy's `hide_parameters` setting keeps submitted values out of its error text.

The logs do contain usernames and IP addresses, and some entries include the requested web address. Access to them should be restricted.

### Error handling

| Situation | Result for the user | Stored data |
|---|---|---|
| Invalid ticket edit | A message explaining the rule | Unchanged |
| Database error while saving a ticket or account | "An unexpected error occurred. Please try again." | Change undone |
| 400, 403, 404 or 500 error | Custom error page without technical details | No partial change saved |

### What has been tested

| Behaviour | Evidence |
|---|---|
| Single-line entries, escaped input, no private exception text and console fallback | [`tests/test_logging.py`](../tests/test_logging.py) |
| Failed saves are undone for both roles, and the same request then works | [`tests/test_db_failures.py`](../tests/test_db_failures.py) |
| Several processes writing to one rotating file | **Not safe.** Entries can be lost, so the console is the main log for a deployed application |
| Logs on the live Render service | Not covered by the automated tests |

---

## 8. Database design, migration and persistence

### Storage

The same models are used in both environments:

| Environment | Database |
|---|---|
| Local development | SQLite file, by default `instance/support.db` |
| Live application | Neon PostgreSQL, using the private `DATABASE_URL` setting in Render |

Two connection settings in [`models.py`](../models.py) support this:

- SQLite does not enforce foreign keys by default, so `enable_sqlite_foreign_keys` turns them on for each connection.
- `pool_pre_ping` tests a saved connection before using it. Hosted databases can close idle connections, which would otherwise make the next request fail.

### Migrations

| Order | Revision | Change |
|---|---|---|
| 1 | `5f2c8d1e7b90` | Creates the four original tables |
| 2 | `a799db9efe81` | Adds `ticket.created_by` and makes `comment.created_at` required |
| 3 | `c3d4e5f6a7b8` | Changes `user.password` to `text`, because scrypt hashes are longer than 128 characters |

`flask setup-db` is run before the application starts. It:

1. compares the database with the versions it knows;
2. stops without making changes if the database is not recognised;
3. asks for confirmation of a backup before upgrading existing tables;
4. applies the migrations and adds any missing default categories.

The command is safe to repeat, but two copies should not run at the same time. A new migration must also be added to `KNOWN_SCHEMAS`.

### Evidence of persistence

- **Automated:** [`tests/test_database.py`](../tests/test_database.py) checks that related records are stored and retrieved, and that invalid foreign keys are refused. [`tests/test_database_setup.py`](../tests/test_database_setup.py) checks that upgrades keep existing records.
- **Manual:** the project author confirmed on the live application that tickets, their status and administrator remarks remained after a Render restart. Screenshots will be provided separately.

---

## 9. Testing and quality assurance

The most recent recorded local run was **368 tests passed**, using Python 3.12 on Windows. The command is `python -m pytest`.

| Area | Test files | Tests |
|---|---|---|
| Validation | `test_validation.py` | 118 |
| Login and access control | `test_auth.py`, `test_access.py` | 59 |
| Tickets and dashboards | `test_tickets.py`, `test_ticket_service.py`, `test_dashboard.py` | 55 |
| Database and migrations | `test_database.py`, `test_database_setup.py` | 56 |
| Failures, errors and logging | `test_db_failures.py`, `test_errors.py`, `test_logging.py` | 56 |
| Startup, deployment files and headers | `test_startup.py`, `test_deployment_config.py`, `test_security_headers.py` | 24 |
| **Total** | | **368** |

These totals count each set of test values separately.

- **Most tests send requests through Flask's test client,** so routes, permissions, validation and storage are checked together. Service tests cover ticket rules directly.
- **Tests are isolated.** [`tests/conftest.py`](../tests/conftest.py) supplies test settings and temporary databases, so the tests do not read `.env` or open the developer's database.
- **Failures are tested deliberately.** Database errors are created during saving to check that changes are undone and private details stay out of the logs.
- **Tests supported the refactoring.** The same user and admin behaviour could be checked before and after the ticket service was extracted.

A [GitHub Actions workflow](../.github/workflows/tests.yml) is configured to run the suite on every push and pull request. This document does not claim a result for it.

**Limits of the tests:** they run on SQLite, not PostgreSQL, and do not control a real browser. PostgreSQL hosting, page layout and the live workflows were checked manually.

---

## 10. Design decisions, trade-offs and limitations

### Decisions

| Decision | Benefit | Cost |
|---|---|---|
| Server-rendered pages | One codebase, with permissions and validation in one place | The page reloads after each action |
| Separate user and admin routes | Each role's permissions are clear | Some similar route code remains |
| Shared ticket service | Ticket rules and saving are written once | Callers must check permissions first |
| Explicit `flask setup-db` command | Several web workers cannot try to create tables at once | It is an extra setup step |
| SQLite locally and PostgreSQL online | Simple local setup and lasting hosted storage | The two databases behave differently in some cases, such as text lengths |
| Safe logs without exception messages | Private data is less likely to leak | Finding the cause may need a local reproduction |
| Free hosting | Publicly available at no cost | The first visit after a quiet period is slow, and usage limits apply |

### Known limitations

**Usability**
- The administrator table scrolls sideways on a narrow phone screen.
- Ticket fields on the dashboards have no visible labels, which also affects screen-reader users.
- The user registration page mentions only the 8-character minimum until a password is rejected.
- The home page does not display messages, so a logout message appears on a later page instead.
- The administrator dashboard has no filter control or division into pages, so a long list would be harder to use.

**Security and operation**
- There is no limit on repeated login attempts; failures are only logged.
- There is no password reset or account management screen.
- If `SECRET_KEY` is missing, the application uses an unsafe placeholder instead of refusing to start. The Render configuration generates a key.
- Pages load Bootstrap from a public content delivery network, so styling depends on that service.

**Data**
- Allowed roles, statuses and unique category names are not enforced by the database.
- Times are stored and shown in UTC without a time-zone label.
