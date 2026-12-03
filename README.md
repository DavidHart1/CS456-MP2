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

For hands-on local testing after setup, run `python manage.py runserver` and
open `http://127.0.0.1:8000/`. This development server uses HTTP;
reliable browser sign-in with the configured secure session cookies requires HTTPS.

### STM-03 contract tests

Run the authentication and demo-initialization contract tests with:

```bash
python manage.py test tasks.test_authentication tasks.test_demo_seed -v 2
```

The one-time initialization design is recorded in
[ADR 0001](./docs/adr/0001-one-time-demo-initialization.md).
Root navigation is documented in
[ADR 0002](./docs/adr/0002-root-route-navigation.md).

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
sessions require HTTPS for reliable browser use. Absolute 30-minute expiry
and logout remain STM-04 work.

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

## Verification Results

- Django system check: Passed
- Migration-consistency check: Passed
- Clean SQLite migrations and seed/reseed across processes: Passed on Windows
- Automated tests: 54 passed on Windows with Python 3.12.10, including root navigation, integrated
  sign-in-to-task-list and CRUD/session-gate checks
- Linux foundation: Previously verified; STM-03 verification pending
- Apple Silicon macOS: Pending verification
- Complete browser/HTTPS platform workflow: Pending implementation and verification

## Project Status

STM-02 foundation, STM-03 sign-in/demo initialization, and STM-05 task CRUD are
integrated. Secure-session expiry and logout, the account directory,
Docker Compose, and HTTPS configuration remain for subsequent tasks.
