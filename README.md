# Secure Task Manager

CS456 - Modern Cybersecurity
Mini Group Project 2 - Part 1 (Blue Team)

## Project Overview

A Django-based task management application designed to
demonstrate secure authentication, server-side session
management, and access control.

## Technology Stack

- Python 3.12
- Django 5.2
- SQLite
- Django Groups and Permissions
- Tailwind CSS 4 (compiled locally; no browser runtime or CDN)

## Local Development Setup

### 1. Clone the repository

```bash
git clone https://github.com/DavidHart1/CS456-MP2.git
cd CS456-MP2
```

### 2. Create a virtual environment

```bash
python3.12 -m venv .venv
```

Activate on Linux or macOS:

```bash
source .venv/bin/activate
```

Activate on Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
python -m pip install -r requirements.txt
```

The compiled CSS is included in the repository. Node.js and npm are not
required to install or run the Django application.

### 4. Configure the local environment

Use [.env.example](./.env.example) as a template for the required settings.
Copy it to `.env` and fill in your private local values; `.env` is gitignored.
Django automatically loads the repository-root `.env` on startup, regardless
of the working directory. Values are read literally, without `${...}`
interpolation. Quote values containing spaces or `#`. Restart Django after
editing `.env`.

Alternatively, export settings in your shell. Exported variables take priority
over `.env` values.

Linux or macOS:

```bash
export DJANGO_SECRET_KEY="$(python -c 'from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())')"
```

Windows PowerShell:

```powershell
$env:DJANGO_SECRET_KEY = python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Keep the secret key private and retain the same key when existing sessions
need to remain valid. Save it in your local `.env` for reuse across terminal
sessions, or configure it in each new shell when using exports only.

### 5. Apply migrations and initialize the local demo

```bash
python manage.py migrate
```

Choose a private local demo password and set `DJANGO_DEMO_PASSWORD` in `.env`
before the first initialization. There is no default password. You can also
set it in the shell instead:

Linux or macOS:

```bash
export DJANGO_DEMO_PASSWORD="$(python -c 'from getpass import getpass; print(getpass("Local demo password: "))')"
```

Windows PowerShell:

```powershell
$env:DJANGO_DEMO_PASSWORD = python -c "from getpass import getpass; print(getpass('Local demo password: '))"
```

Then initialize the accounts:

```bash
python manage.py seed_demo
```

Keep the password in your ignored local `.env` or process environment, not
source code or committed documentation. No manual export is needed when using
`.env`; exported values override the file.
Tests use a separate test-only fixture and do not require your demo password.

The seed command initializes the demo once. Repeating it preserves existing
accounts, password hashes, renamed/completed tasks, and deleted sample tasks;
it does not require the password again or reset passwords when the environment
value changes. Missing/empty passwords on first initialization fail without
creating demo data. Conflicting demo usernames also fail without overwriting
existing accounts; resolve the conflict before retrying.

### 6. Run system checks

```bash
python manage.py check
```

### 7. Run automated tests

```bash
python manage.py test tasks -v 2
```

For hands-on local testing after setup, activate the Python environment and run:

```bash
python manage.py runserver
```

Open `http://127.0.0.1:8000/`. Django serves the committed stylesheet without a
frontend build step. The optional `npm run dev` shortcut also starts Django;
it does not rebuild CSS.

The CSS source is [tasks/static_src/app.css](./tasks/static_src/app.css);
the compiled [tasks/static/tasks/app.css](./tasks/static/tasks/app.css) is
committed alongside it. Only contributors changing template utilities, form
widget classes, or CSS source need Node.js 24 LTS (including npm). To rebuild:

```bash
npm ci
npm run build:css
```

Commit the regenerated stylesheet with the source changes. The package lockfile
pins the build dependencies; `node_modules` remains ignored. For continuous CSS
rebuilding, use `npm run watch:css` in a second terminal while Django is running,
then run `npm run build:css` to produce the minified version before committing.
Use `python manage.py findstatic tasks/app.css` to verify Django can locate it.
No external fonts, CSS CDN, or JavaScript are required for the existing workflows.
The shared layout and accessibility criteria are specified in UX-01 / REQ-028
in [SPEC.md](./SPEC.md), with the build decision in
[ADR 0004](./docs/adr/0004-tailwind-css-presentation.md).

The development server uses HTTP;
reliable browser sign-in with the configured secure session cookies requires HTTPS.
Docker/Compose and HTTPS proxy setup remain STM-09 work. When those builds are
added, they must include the committed CSS in static-asset collection/delivery;
they do not need Node or CSS compilation for normal startup. Their
absence is not evidence that the container acceptance checks pass.

For a Python-only backend test run, CSS compilation is not required. These tests
verify template markup and application behavior, not browser styling.

### STM-03 contract tests

Run the authentication and demo-initialization contract tests with:

```bash
python manage.py test tasks.test_authentication tasks.test_demo_seed -v 2
```

The one-time initialization design is recorded in
[ADR 0001](./docs/adr/0001-one-time-demo-initialization.md).
Root navigation is documented in
[ADR 0002](./docs/adr/0002-root-route-navigation.md).

### STM-04 session contract tests

```powershell
.\.venv\Scripts\python.exe manage.py test tasks.test_sessions -v 2
```

These contracts cover fixed 30-minute expiry, protected reads and writes,
stale forms, POST-only logout, CSRF, and old-session replay. They exercise
production login/logout and task routes as well as isolated test-only session
write probes. The rendered Sign out form is checked on task pages, including
empty lists and validation errors, then submitted through CSRF enforcement.
Account-directory integration and live HTTPS/browser verification remain separate.

## Local Demo Accounts and Sign-in

| Username | Password | Role |
| --- | --- | --- |
| `user1` | Your initial `DJANGO_DEMO_PASSWORD` value | Standard user |
| `user2` | Your initial `DJANGO_DEMO_PASSWORD` value | Standard user |
| `admin` | Your initial `DJANGO_DEMO_PASSWORD` value | Administrator |

These accounts are for local coursework only. Each standard user starts with
one `Open` sample task. The administrator receives the dedicated directory
permission without Django staff or superuser privileges. Passwords are stored
as independently salted Django hashes.

GET or HEAD `/` redirects to `/login/` for anonymous or invalid sessions and
`/tasks/` for authenticated sessions. The redirect ignores `next` and does not
renew the session or change application data; other methods are rejected.

GET `/login/` displays the CSRF-protected sign-in form. Valid active-account
credentials establish a fresh database-backed session and redirect to `/tasks/`.
Invalid credentials receive a generic error. Already-signed-in GET/POST visits
redirect without changing the account, session identifier, or existing expiry.
Submitted `next` values are ignored; other HTTP methods return `405`.
The integrated STM-05 routes now open the authenticated user's task list and
provide owner-scoped task CRUD, with direct `/login/` redirects for invalid
sessions.

Session cookies are `Secure`, `HttpOnly`, and `SameSite=Lax`. Automated sign-in
tests use HTTPS requests; they are not live HTTPS verification. The HTTPS proxy
is not implemented yet, so the browser workflow is incomplete: authenticated
sessions require HTTPS for reliable browser use.

## Secure Sessions

Successful sign-in sets one absolute server-clock deadline 30 minutes later.
Normal activity, session writes, and authenticated sign-in revisits do not
extend it. Django's database backend rejects the session at the deadline even
if the browser retains the cookie; deleting expired rows is not required for
enforcement.

POST `/logout/` with a valid CSRF token deletes the current server-side session
before redirecting to `/login/`. Replaying its old identifier cannot authenticate;
other sessions remain valid. Authorized GET and other non-POST requests return
`405` without signing out. Missing or invalid CSRF on an unsafe request returns
`403` without signing out.

Protected views use Django's
`login_required(login_url="/login/", redirect_field_name=None)` decorator.
Requests without a valid authenticated session redirect directly to `/login/`;
no original action is replayed after sign-in. Apply this same gate to future
task/account views, outside their HTTP-method decorators. Keep Django's CSRF
middleware enabled; unsafe requests must pass CSRF before reaching the gate.
Every authenticated task page has a Sign out button in a separate
CSRF-protected POST form, including the empty list, create/rename forms,
validation errors, task details, and delete confirmation. Signing out discards
unsaved form edits without applying them. The shared
`tasks/authenticated_navigation.html` include can also serve the future account
directory; never replace the form with a GET logout link.

Existing sessions created before STM-04 should be signed out and signed in again
to receive the new deadline.

## STM-02 Implementation

- Django project and application scaffold
- SQLite database configuration
- Task model with user ownership
- Open and Done task statuses
- Maximum title length of 1024 characters
- Administrator group and dedicated directory permission
- Database migrations
- Environment-based Django secret key
- Default Django admin URL removed
- Five automated tests

## STM-03 Implementation

- Django sign-in with literal password handling and generic credential errors
- Anonymous session rotation and authenticated-session preservation
- CSRF protection, fixed task-list redirects, and GET/POST-only sign-in
- Database-session and secure-cookie configuration prerequisite for STM-04
- Atomic, one-time demo initialization with a persistent marker migration
- Environment-configured demo password with no hardcoded fallback
- Explicit failure and rollback for missing passwords or conflicting usernames

## STM-04 Implementation

- Absolute 30-minute database session expiry (SEC-05)
- Authenticated POST logout and immediate server-side invalidation (FUNC-01, SEC-04)
- Shared Sign out navigation form on authenticated task pages (FUNC-01, HARD-03)
- Reusable Django route-gate pattern with fixed sign-in redirects (SEC-06)
- CSRF, safe-method, stale-form, and old-session replay contracts (HARD-03)
- Preserved login rotation and secure-cookie settings (SEC-02, SEC-03)

The session suite verifies expiry with test-only session-write probes and actual
task forms. Rendered-form submission checks CSRF failures, logout invalidation,
replayed-cookie denial on task reads/writes, and unchanged task data after
signing in again. Account-directory integration and real HTTPS cookie inspection
remain outstanding.

## Verification Results

- Django system check: Passed
- Migration-consistency check: Passed
- Clean SQLite migrations and seed/reseed across processes: Passed on Windows
- Automated tests: 68 passed on Windows with Python 3.12.10, including 14 STM-04
  session/logout tests, root navigation, and integrated CRUD/session guards
- Live HTTP test with an isolated database: login, rendered logout form,
  method/CSRF guards, server-side invalidation, real-task old-key replay, and
  re-login passed; explicit cookie transport, not HTTPS/browser evidence
- Linux foundation: Previously verified; STM-03 verification pending
- Apple Silicon macOS: Pending verification
- Complete browser/HTTPS platform workflow: Pending implementation and verification

## Project Status

STM-02 foundation, STM-03 sign-in/demo initialization and root navigation,
STM-04 session expiry and logout, and STM-05 task CRUD are integrated.
The account directory, Docker Compose, and HTTPS configuration remain for
subsequent tasks.
