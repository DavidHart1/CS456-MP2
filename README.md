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
The Docker/Compose and HTTPS proxy setup is documented below. The container
image includes the committed CSS without requiring Node or CSS compilation.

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
Account-directory tests are included in the full suite. Live HTTPS/browser verification remains separate.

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
tests use HTTPS requests. The container workflows below provide the real HTTPS
proxy; STM-04 session expiry and logout are now integrated from main.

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
`tasks/authenticated_navigation.html` include also serves the account
directory; never replace the form with a GET logout link.

Existing sessions created before STM-04 should be signed out and signed in again
to receive the new deadline.
## Container HTTPS setup (STM-09)

Both workflows use the same nonroot Python 3.12 application image, Gunicorn,
SQLite/database sessions, and Caddy at **https://localhost:8443**. Only Caddy
publishes a host port, bound to IPv4 loopback; do not publish Django's port.
No host Python installation or host database is required for container startup.
The host virtual environment is only needed for native development above.
The container profile inherits the application's base settings, including its
installed apps, middleware, authentication, and session configuration, then
overrides the container-specific database and HTTPS settings.

First copy `.env.example` to `.env` and set your private secret key and initial
demo password. **Single-quoted dotenv values** preserve literal `$`,
`${...}`, spaces and `#`. Django/python-dotenv recognizes escaped quotes and
backslashes, but Compose's dotenv parser handles backslash escapes differently.
For values containing backslashes, explicitly export the intended literal
secret/password before **every Compose invocation** instead of relying on its
file parsing. The export examples below preserve the entered value; do not
silently rewrite the file or assume the same escape syntax in both parsers.
Exported process variables take priority. Never commit or share values, run
unfiltered environment/container inspection, or paste expanded Compose config.
The demo password is required only for an empty database; keep the secret key
stable to retain sessions. Containers do not import your native `db.sqlite3`.

### Docker Compose (Windows, macOS including Apple Silicon, Linux)

Install Docker with Linux-container support and the Compose v2 plugin; confirm
`docker info` and `docker compose version` succeed. The selected Python/Caddy
images have amd64 and arm64 manifests. Start from the repository root:

For complex values, enter the intended literal values without dotenv quotes
or escaping. In PowerShell, masked input avoids putting them in shell history:

```powershell
$env:DJANGO_SECRET_KEY = [pscredential]::new('unused', (Read-Host 'Private secret key' -AsSecureString)).GetNetworkCredential().Password
$env:DJANGO_DEMO_PASSWORD = [pscredential]::new('unused', (Read-Host 'Initial demo password' -AsSecureString)).GetNetworkCredential().Password
```

In Bash on Linux/macOS:

```bash
printf 'Private secret key: '; IFS= read -r -s DJANGO_SECRET_KEY; printf '\n'; export DJANGO_SECRET_KEY
printf 'Initial demo password: '; IFS= read -r -s DJANGO_DEMO_PASSWORD; printf '\n'; export DJANGO_DEMO_PASSWORD
```

Retain the same key and remember the initial password. File-based setup remains
available for values not affected by the parser difference. Neither expanded
`docker compose config` nor `config --environment` is safe to share with real
credentials; use only `config --quiet`.

```text
docker compose config --quiet
docker compose up --build -d --wait
docker compose ps
docker compose exec web python manage.py check
docker compose exec web python manage.py makemigrations --check --dry-run
docker compose exec web python manage.py test tasks -v 2 --settings=secure_task_manager.settings
```

The existing application tests use Django's native settings because some test
clients intentionally make HTTP requests. This does **not** disable HTTPS
redirection in the running server; container-profile tests cover that boundary.

Export **only the public root certificate** (create `.local-certs` first with
`mkdir .local-certs`, or `New-Item -ItemType Directory -Force .local-certs`):

```text
docker compose cp caddy:/data/caddy/pki/authorities/local/root.crt .local-certs/compose-root.crt
```

Follow the trust steps below, then open the exact HTTPS URL and sign in with
the demo accounts above. Do not bypass a certificate warning.

Stop/start retains application data and the CA:

```text
docker compose stop
docker compose start --wait
```

**Destructive reset: this deletes all app data and sessions for the selected
project.** Do this only on your intended disposable demo, not a teammate's
project. Keep the Caddy volumes so the trusted CA remains unchanged.
Before stopping, identify the database volume using
`docker volume ls --filter label=com.docker.compose.project=<project> --filter label=com.docker.compose.volume=app-data`,
then inspect the candidate with
`docker volume inspect <exact-app-volume>`. Verify its
`com.docker.compose.project` matches your project and
`com.docker.compose.volume` is `app-data`. Then:

```text
docker compose down
docker volume rm <exact-app-volume>
docker compose up --build -d --wait
```

Use the same `-p <project>` option on **every** Compose command when selecting a
nondefault project. Reset needs the initial demo password again. Do not use
`down -v`, global volume prune, or delete your native database as a substitute.

### Native WSL containers (`wslc.exe`, without Docker Desktop)

This addition to the original Compose contract is documented in
[ADR 0003](./docs/adr/0003-native-wsl-container-support.md).

Requires Windows with WSL package 2.9.3+; the native workflow has been exercised
on WSL/WSLc 3.0.5.0. Check `wsl --version`. The launcher finds `wslc.exe` on
PATH or at `C:\Program Files\WSL\wslc.exe`; no global PATH edit is necessary.
The WSL package version is distinct from a distro's WSL 2 mode.

From PowerShell in the repository root:

```powershell
.\docker\wslc.ps1 -Action build
.\docker\wslc.ps1 -Action up
.\docker\wslc.ps1 -Action status
.\docker\wslc.ps1 -Action check
.\docker\wslc.ps1 -Action test
.\docker\wslc.ps1 -Action export-ca
```

The exported public certificate is
`.local-certs\secure-task-manager-wslc-root.crt`. Trust it explicitly below.
Use `-Project <unique-lowercase-name>` consistently for an isolated project.
Optional `-EnvFile <absolute-path>` selects a different private dotenv file.
Do not pass the shared quoted `.env` to WSLc's raw `--env-file`: that parser
retains quotes. The launcher mounts it read-only into **web only**, where
Django's existing literal dotenv loader reads it; process overrides are passed
by variable name, never secret values in command arguments.

```powershell
.\docker\wslc.ps1 -Action restart
.\docker\wslc.ps1 -Action stop
.\docker\wslc.ps1 -Action up
# DELETES ALL APP DATA for this project; preserves the CA:
.\docker\wslc.ps1 -Action reset -ConfirmReset
```

`stop` removes only the owned containers, retaining named volumes/network.
`up` recreates owned containers and waits for backend readiness; migrations and
one-time seeding run on each startup without resetting existing data/passwords.
The launcher verifies checkout ownership labels before changing resources and
cleans up partially started containers on failure. Volumes remain for diagnosis.
It never prunes resources, changes global WSL settings, or terminates a session.
Use the same checkout path for existing resources; a moved checkout intentionally
fails ownership validation and requires explicit manual reconciliation.

Native WSLc 3.0.5.0 has no Compose command; this launcher is a separate workflow,
not an alias to Docker Desktop. Its data/CA stores are separate from Docker.
Do not run both workflows on port 8443 simultaneously. Stop your active project
before switching; never kill another process to free the port.

For a **Linux browser running under WSLg**, confirm
`wslinfo --networking-mode` in that distro. NAT-mode Linux-to-Windows localhost
access failed in verification; mirrored mode passed strict-CA HTTPS access from
both Windows and Fedora. See [Microsoft's networking guidance](https://learn.microsoft.com/en-us/windows/wsl/networking#mirrored-mode-networking).
Any WSL configuration change/restart is a manual, user-approved prerequisite
because it can affect other work. Do not broaden the host binding or firewall
to work around this. Trust the public CA separately in Windows and the WSLg
browser/distro; Windows trust is not automatically Linux browser trust.

### Explicit public CA trust (and removal)

First verify the exported certificate's identity against the running Caddy
certificate. Export the public root a second time directly from the selected running
container and compare SHA-256 file hashes using `Get-FileHash` (Windows) or
`sha256sum` (Linux) / `shasum -a 256` (macOS). Use `certutil -dump` (Windows) or
`openssl x509 -in <public-root.crt> -noout -subject -fingerprint -sha256`
to inspect the certificate before trusting it. Never export `root.key` or
the complete CA data directory.

- **Windows:** import the verified `.crt` through `certmgr.msc` into the current
  user's *Trusted Root Certification Authorities*, or use
  `certutil -user -addstore Root <public-root.crt>`. Confirm the identity in
  the certificate UI. Remove that exact certificate later through the same
  UI or `certutil -user -delstore Root <certificate-thumbprint>`.
- **macOS:** import the public certificate into your login keychain with
  Keychain Access and explicitly allow SSL trust for that certificate. Restart
  the browser. Remove that exact certificate in Keychain Access to untrust.
- **Linux/WSLg:** use your distro's documented CA installation/removal commands.
  Debian/Ubuntu: copy the public `.crt` to
  `/usr/local/share/ca-certificates/stm09-local.crt` using `sudo`, then run
  `sudo update-ca-certificates`; remove that exact file and rerun to untrust.
  Fedora: copy it to `/etc/pki/ca-trust/source/anchors/stm09-local.crt`, then
  run `sudo update-ca-trust`; remove that exact file and rerun to untrust.
  Use a unique filename if trusting more than one runtime's CA.
- **Browsers:** check the actual browser's certificate store. Firefox or a
  Chromium profile using a separate store may require importing the same
  public CA under certificate authorities and enabling website trust; remove
  it there too when finished. OS/CLI trust alone is not browser evidence.

Trust changes are explicit user actions, not performed by the launcher.
A non-installing HTTP check is `curl --cacert <public-root.crt> https://localhost:8443/login/`.
This verifies TLS without `-k`, but does not replace a real browser walkthrough.
Resetting only app data retains the CA; deleting Caddy storage creates a new
CA and requires verifying/replacing the old trust entry.

### Troubleshooting and verification limits

- Missing secret or first-run password: fill in your private configuration and
  retry. Never dump it into logs. Empty required values fail rather than falling
  back to test/default credentials.
- Startup/permissions: use `docker compose logs web` or native
  `& 'C:\Program Files\WSL\wslc.exe' logs <project>-web`. The backend must
  become healthy before the proxy is started; migration/seed failures are fatal.
- Port in use: stop only the intended project using its matching workflow.
- Untrusted TLS or WSLg connection refused: verify the correct runtime's CA,
  host/browser trust, exact localhost URL, and mirrored networking separately.
- Container regressions: run the documented suite; also verify all three
  sign-ins, task detail, invalid-CSRF rejection, and edited/deleted/new tasks
  after restart on disposable data. Neither workflow implements STM-04 itself.

Actual Compose startup, native macOS/Linux host walkthroughs, real Windows/WSLg
browser trust, and a teammate's README-only acceptance remain unverified.
Compose syntax, loopback/secret boundaries, its backslash-parsing difference,
and exact process-export precedence were checked using synthetic values with
the official Compose CLI; that is not Docker-daemon startup evidence.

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
signing in again. Account-directory tests are now included in the full suite;
final live HTTPS cookie inspection remains separate.

## Verification Results

- Django system check: Passed
- Migration-consistency check: Passed
- Clean SQLite migrations and seed/reseed across processes: Passed on Windows
- Automated tests: 68 passed on Windows with Python 3.12.10, including 14 STM-04
  session/logout tests, root navigation, and integrated CRUD/session guards
- Live HTTP test with an isolated database: login, rendered logout form,
  method/CSRF guards, server-side invalidation, real-task old-key replay, and
  re-login passed; explicit cookie transport, not HTTPS/browser evidence
- Linux (campus machine, Python 3.13.5): All 99 automated tests passed in
  12.085 seconds using `python manage.py test tasks -v 2`. The system check
  reported no issues and `makemigrations --check --dry-run` found no changes.
  This was a native Python run, not a Docker or live HTTPS test.
- Apple Silicon macOS: Pending verification
- Complete browser/HTTPS platform workflow: Pending browser/platform verification
- STM-09: native WSLc application build/startup, trusted-CA HTTPS login for all
  accounts, invalid-CSRF/origin denial, CRUD persistence/session retention across
  restart/recreation, and explicit CA-preserving app reset passed on Windows.
  These are implementation checks, not all-platform or browser sign-off.
- STM-09 regression suite before the STM-04 rebase: 58 tests passed natively
  and in the Linux container. After rebasing onto main with STM-04, all 72
  host tests and system/migration checks passed; the container suite has not
  yet been rerun against that rebased source.

## Project Status

The application includes sign-in, demo accounts, server-side sessions, owner-scoped
task CRUD, the read-only administrator directory, input validation and CSRF
protection. Docker Compose/Caddy and native WSLc setup are included, along
with functional and security tests. Verification results and remaining live
platform checks are listed above.

## Specifications

[Final specifications PDF](./SPECIFICATIONS.pdf)
