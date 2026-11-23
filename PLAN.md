# Implementation Plan: Secure Task Manager

Read [INTENT.md](./INTENT.md) and [SPEC.md](./SPEC.md) before starting. The spec is authoritative, including its route and permission contract. Pick a task whose prerequisites are complete; tasks without dependencies can start in parallel. Include the stated automated check with each implementation task unless the check is assigned to a separate verification task. Record evidence by requirement ID.

## Foundation

| Task | Depends on | Deliverable and acceptance check |
| --- | --- | --- |
| `django-scaffold` | None | Create the Django project with SQLite and a repeatable Django test command. Verify migrations and Django's system check pass on an empty database without an external service. |
| `task-model` | `django-scaffold` | Add the task schema and migration: owner, title, and `Open`/`Done` status. Verify a task persists with the correct owner and defaults to `Open` (`FUNC-04`). |
| `directory-permission` | `django-scaffold` | Define the dedicated account directory permission and its administrator role mapping. Verify it can be granted to a user who is neither staff nor superuser (`SEC-08`). |
| `demo-seed` | `task-model`, `directory-permission` | Seed the three accounts and two sample tasks on first initialization. Verify a second initialization against the same database neither duplicates rows nor recreates a deleted sample task (`OPS-03`, `OPS-05`). |
| `compose-storage` | `demo-seed` | Build a Django service for `amd64` and `arm64`, initialize the database at startup, and mount SQLite on a persistent volume. Verify startup runs migrations and initializes the volume without publishing a Django host port (`OPS-01`, `OPS-03`, `OPS-05`). |
| `local-https` | `compose-storage` | Add the local HTTPS proxy and publish only its loopback port `8443`. Verify Django receives the correct HTTPS scheme through the trusted proxy and that the public CA certificate can be exported without its private key (`OPS-01`). |
| `platform-owners` | None | Assign a teammate to each supported platform check: Windows, Apple Silicon macOS, and Linux. Record any unstaffed platform as a verification gap (`OPS-02`). |

## Authentication and sessions

| Task | Depends on | Deliverable and acceptance check |
| --- | --- | --- |
| `session-backend` | `django-scaffold` | Configure database-backed sessions and the `Secure`, `HttpOnly`, and `SameSite=Lax` cookie attributes. Inspect the configured session generator for the entropy requirement and verify cookie settings in a Django test (`SEC-02`, `SEC-03`). |
| `sign-in` | `session-backend` | Implement `/login/`. Verify valid active credentials redirect to `/tasks/` with a fresh server-backed session, an existing anonymous ID is retired, and invalid credentials leave the visitor anonymous with the specified generic error. An already signed-in user is redirected without changing accounts or creating a new session (`FUNC-01`, `SEC-01`, `SEC-02`, `HARD-01`). |
| `session-expiry` | `sign-in` | Set and enforce the fixed 30-minute deadline. Use a controlled clock to verify acceptance just before expiry and rejection at expiry, and verify normal activity and revisiting sign-in do not extend it (`SEC-05`, `FUNC-01`). |
| `session-gate` | `sign-in` | Provide a reusable signed-in check for protected routes. Using a test-only view, verify missing and unknown sessions redirect to sign-in without running the protected action. Check expired and signed-out states on finished routes in `request-guards` (`SEC-06`). |
| `sign-out` | `session-gate` | Implement POST `/logout/`. Verify the current session record is invalidated before the redirect to `/login/`, the old identifier no longer authenticates, and GET does not sign the user out (`FUNC-01`, `SEC-04`). |

## Protected features

| Task | Depends on | Deliverable and acceptance check |
| --- | --- | --- |
| `task-detail` | `task-model`, `session-gate` | Show title and status on `/tasks/<id>/`. Verify the owner can view it and a second standard user or administrator gets the same `404` as for a nonexistent task (`FUNC-03`, `SEC-07`). |
| `task-list` | `task-detail` | Show owner-only tasks with links to their details, titles, and statuses. Verify list and empty states; `task-create` adds the create link to both (`FUNC-02`, `FUNC-03`, `SEC-07`). |
| `task-create` | `task-list` | Implement create form and list navigation. Use shared server-side title validation: trim, require nonblank input, and accept up to 1,024 characters after trimming. Verify the title boundary cases, correct owner, `Open` status, and redirect to the list (`FUNC-02`, `FUNC-04`, `FUNC-06`, `SEC-07`). |
| `task-rename` | `task-create` | Implement title-only editing using the shared validator. Verify valid and invalid cases on both task statuses, unchanged ownership and status, correct redirect, and `404` for non-owners (`FUNC-05`, `FUNC-06`, `SEC-07`). |
| `task-status` | `task-detail` | Implement explicit POST status changes. Verify completing and reopening preserve the title, invalid statuses do not write, non-owners get `404`, and success redirects to detail (`FUNC-07`, `SEC-07`, `HARD-01`). |
| `task-delete` | `task-list` | Implement GET confirmation and POST deletion. Verify opening confirmation and canceling leave the task unchanged, confirming removes it and returns to the list, and non-owners get `404` (`FUNC-08`, `SEC-07`). |
| `account-directory` | `directory-permission`, `session-gate`, `task-list` | Add the read-only `/accounts/` page and administrator navigation. Verify the administrator sees usernames and roles, a standard user's direct request gets `403`, and there is no account mutation (`FUNC-10`, `SEC-08`). |

## Automated integration checks

| Task | Depends on | Deliverable and acceptance check |
| --- | --- | --- |
| `request-guards` | `session-expiry`, `sign-out`, `task-rename`, `task-status`, `task-delete`, `account-directory` | Check the finished route contract with CSRF enforcement enabled. Missing or invalid CSRF tokens get `403` without side effects. Unsupported methods cannot write. Missing, unknown, expired, and signed-out sessions redirect from protected reads and writes that pass applicable CSRF checks. Submit a stale form with a valid CSRF token and verify re-sign-in opens the list without applying the write (`SEC-06`, route contract). |
| `input-review` | `task-rename`, `task-status`, `task-delete`, `account-directory`, `sign-out` | Verify server-side input validation, including malformed IDs and unsupported statuses. Confirm harmless HTML-like titles render as literal text, credentials are not rewritten, and input-dependent queries use the ORM or bound parameters (`HARD-01`). |
| `task-persistence` | `sign-out`, `task-rename`, `task-status`, `task-delete` | Add a workflow test that creates, renames, completes, and deletes tasks, then checks the saved results after reload and after signing out and back in (`FUNC-09`). |

## Local verification and handoff

| Task | Depends on | Deliverable and acceptance check |
| --- | --- | --- |
| `setup-readme` | `local-https` | Document prerequisites, Compose startup, `https://localhost:8443`, per-platform CA trust steps, demo credentials, the test command, and a demo reset with a data-loss warning. Confirm the trust steps use only the public CA certificate (`OPS-04`). |
| `live-https` | `setup-readme`, `sign-in`, `task-list` | Follow the README on a clean local setup. Verify the URL loads without bypassing warnings, only the proxy publishes a loopback port, and the real HTTPS sign-in response sets all required session cookie attributes (`OPS-01`, `SEC-03`). |
| `live-restart` | `setup-readme`, `task-rename`, `task-status`, `task-delete`, `account-directory` | On a disposable Compose setup, verify the documented credentials and initial seed data. Create a task, delete one sample task, and rename and complete the other. Stop and start with the data volume retained and verify no changes were lost or seed rows duplicated. Follow the documented reset and verify the initial state returns (`OPS-03`, `OPS-04`, `OPS-05`). |
| `verify-windows` | `platform-owners`, `setup-readme`, `task-list` | On Windows, follow the README from a clean setup through CA trust, sign-in, and opening a task. Record the result (`OPS-02`). |
| `verify-macos` | `platform-owners`, `setup-readme`, `task-list` | Repeat the clean setup and task smoke check on Apple Silicon macOS. Record the result (`OPS-02`). |
| `verify-linux` | `platform-owners`, `setup-readme`, `task-list` | Repeat the clean setup and task smoke check on Linux. Record the result (`OPS-02`). |
| `handoff-evidence` | `request-guards`, `input-review`, `task-persistence`, `live-https`, `live-restart`, `verify-windows`, `verify-macos`, `verify-linux` | Have a teammate start the app, sign in, and run the full automated suite using only the README. Index each spec requirement to its passing test or recorded live check. Flag any platform that could not be verified; do not count it as passed (`OPS-02`, `OPS-04`). |
