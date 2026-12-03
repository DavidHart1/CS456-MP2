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

### STM-03 contract tests

Run the authentication and demo-initialization contract tests with:

```bash
python manage.py test tasks.test_authentication tasks.test_demo_seed -v 2
```

The one-time initialization design is recorded in
[ADR 0001](./docs/adr/0001-one-time-demo-initialization.md).

### STM-04 session contract tests

```powershell
.\.venv\Scripts\python.exe manage.py test tasks.test_sessions -v 2
```

These contracts cover fixed 30-minute expiry, protected reads and
writes, stale forms, POST-only logout, CSRF, and old-session replay. They use
the production login/logout routes and isolated test-only protected views;
they do not add task pages or prove protection on future task/account routes.
Live HTTPS/browser verification remains separate.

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

GET `/login/` displays the CSRF-protected sign-in form. Valid active-account
credentials establish a fresh database-backed session and redirect to `/tasks/`.
Invalid credentials receive a generic error. Already-signed-in GET/POST visits
redirect without changing the account, session identifier, or existing expiry.
Submitted `next` values are ignored; other HTTP methods return `405`.

Session cookies are `Secure`, `HttpOnly`, and `SameSite=Lax`. Automated sign-in
tests use HTTPS requests; they are not live HTTPS verification. The HTTPS proxy
and task-list page are not implemented yet, so the browser workflow is incomplete:
the successful `/tasks/` redirect currently reaches a `404`, and authenticated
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
Future authenticated UI should sign out with a POST form containing
`{% csrf_token %}`, never a GET link.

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
- Reusable Django route-gate pattern with fixed sign-in redirects (SEC-06)
- CSRF, safe-method, stale-form, and old-session replay contracts (HARD-03)
- Preserved login rotation and secure-cookie settings (SEC-02, SEC-03)

The session suite verifies the route-gate pattern using test-only protected
views. Applying it to actual task/account routes remains STM-05/STM-07 work;
finished-route acceptance and real HTTPS cookie inspection remain outstanding.

## Verification Results

- Django system check: Passed
- Migration-consistency check: Passed
- Clean SQLite migrations and seed/reseed across processes: Passed on Windows
- Automated tests: 42 passed on Windows with Python 3.12.10 (including 11 STM-04 tests)
- Live HTTP test with an isolated database: login, logout method/CSRF guards,
  server-side invalidation, and old-key replay passed; not HTTPS/browser evidence
- Linux foundation: Previously verified; STM-03 verification pending
- Apple Silicon macOS: Pending verification
- Complete browser/HTTPS platform workflow: Pending implementation and verification

## Project Status

STM-02 foundation, STM-03 sign-in/demo initialization, and STM-04 session expiry
and logout are implemented locally. Task management, the account directory,
their session-gate integration, Docker Compose, and HTTPS configuration remain
for subsequent tasks.
