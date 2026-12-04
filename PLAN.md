# Implementation Plan: Secure Task Manager

Read [INTENT.md](./INTENT.md) and [SPEC.md](./SPEC.md) before starting. The spec is authoritative, including its route and permission contract. Pick a task whose prerequisites are complete; tasks without dependencies can start in parallel. Include the stated automated check with each implementation task unless the check is assigned to a separate verification task. Record evidence by requirement ID.

## Epic and technical context

- **Course:** CS456 - Modern Cybersecurity
- **Project:** Mini Group Project 2 - Part 1 (Blue Team)
- **Priority:** High
- **Status:** To Do
- **Assignee:** Project Team

Implement the agreed Secure Task Manager using Python 3.12, Django, server-rendered HTML/CSS/JavaScript, SQLite, and Django database-backed sessions. Docker Compose runs the Django service on Debian-based `python:3.12-slim` behind Caddy HTTPS/TLS at `https://localhost:8443`. Support Windows, macOS (including Apple Silicon), and Linux development hosts. Use Git/GitHub for team review and Kali Linux for security acceptance testing and Part 2 preparation.

The committed intent and specification supply the scope constraints: personal tasks only, read-only administrator directory, no general-purpose Django admin exposure, and no public deployment or Part 2 execution. No framework migration is planned; retain Django's authentication, ORM, template escaping, CSRF middleware, and database session facilities rather than replacing them with custom security primitives.

## Agreed task breakdown

All epic items start unchecked. The detailed tasks below refine these items rather than introduce separate scope. Dependencies are completion prerequisites; feature development can proceed in parallel where its detailed prerequisites permit.

| Status | Task | Depends on | Detailed work and completion evidence |
| --- | --- | --- | --- |
| [ ] | STM-01: Security Requirements and QAS | None | Review the specification with teammates; document QAS 1-4, SEC-01 through SEC-08, and supplemental password, validation, and CSRF requirements. Agree the acceptance evidence and role boundaries before implementation. |
| [ ] | STM-02: Django Project and Environment Setup | STM-01 | `django-scaffold`, `task-model`, `directory-permission`, `platform-owners`: Python 3.12 project, SQLite migrations, repeatable test command, role mapping, and assigned platform reviewers. |
| [ ] | STM-03: User Authentication | STM-02 | `sign-in`, `root-entry`, `demo-seed`: active-account authentication, root navigation, generic credential errors, hashed passwords, and three idempotently seeded demo accounts. Coordinate session setup with STM-04. |
| [ ] | STM-04: Secure Session Management | STM-02 | `session-backend`, `session-expiry`, `session-gate`, `sign-out`, `logout-ui`: database sessions, login rotation, required cookie flags, absolute 30-minute expiry, protected-route redirects, server-side logout invalidation, and a visible CSRF-protected Sign out form. `session-expiry` requires the STM-03 sign-in subtask; `logout-ui` requires the logout endpoint and task-list UI. |
| [ ] | STM-05: Task Management (CRUD) | STM-02 | `task-detail`, `task-list`, `task-create`, `task-rename`, `task-status`, `task-delete`, `task-persistence`: complete personal-task workflow and saved changes. Protected views require STM-04's `session-gate`; completion requires STM-06 and STM-08 guards. |
| [ ] | STM-06: Task Ownership and Access Control | STM-02 | Implement owner-scoped queries with each STM-05 view, derive creation ownership from the session, and verify both standard users and administrators cannot access another user's tasks. Protected routes require STM-04's `session-gate`. |
| [ ] | STM-07: Administrator Account Directory | STM-02 | `account-directory`: dedicated permission, administrator navigation, usernames and roles only, standard-user `403`, and no account mutations. Requires `session-gate` and `task-list`. |
| [ ] | STM-08: Input Validation and CSRF Protection | STM-02 | Shared title validation and `input-review`/`request-guards`: validate IDs and statuses, escape text, use ORM/bound parameters, and enforce CSRF on login, logout, and every task mutation. Final checks require the completed routes. |
| [ ] | STM-09: Docker, HTTPS and Portability | STM-02 | `compose-storage`, `local-https`, `setup-readme`, `live-https`, `live-restart`, and platform checks: persistent volumes, Caddy TLS, loopback-only proxy port, CA trust instructions, and verified startup on all three host platforms. Storage startup requires `demo-seed`; live checks require the applicable features. |
| [ ] | STM-10: Functional Acceptance Testing | STM-03, STM-04, STM-05, STM-06, STM-07, STM-08, STM-09 | Run all FUNC and OPS checks; record the task workflow, directory behavior, seed/restart/reset results, and each supported platform's actual result. |
| [ ] | STM-11: Security Acceptance Testing | STM-03, STM-04, STM-05, STM-06, STM-07, STM-08, STM-09 | Run all SEC and HARD checks, including controlled expiry boundaries, cookie inspection, old-session replay, ownership, directory permissions, hashing, validation, and CSRF. Record HTTPS checks from Kali Linux against the team-owned demo environment. |
| [ ] | STM-12: Documentation and Final Submission | STM-01, STM-10, STM-11 | `handoff-evidence`, `submission-package`: teammate README walkthrough, peer review, public repository, source and container files, demo credentials, test evidence, PDF specification, Canvas post with GitHub link, and merge into main. |

## Foundation

| Task | Depends on | Deliverable and acceptance check |
| --- | --- | --- |
| `django-scaffold` | STM-01 | Create the Python 3.12 Django project with SQLite and a repeatable Django test command. Verify migrations and Django's system check pass on an empty database without an external service. |
| `task-model` | `django-scaffold` | Add the task schema and migration: owner, title, and `Open`/`Done` status. Verify a task persists with the correct owner and defaults to `Open` (`FUNC-04`). |
| `directory-permission` | `django-scaffold` | Define the dedicated account directory permission and its administrator role mapping. Verify it can be granted to a user who is neither staff nor superuser (`SEC-08`). |
| `demo-seed` | `task-model`, `directory-permission` | Seed the three accounts using Django's password-setting API and two sample tasks on first initialization. Verify password hashes with Django's hasher and verify a second initialization against the same database neither duplicates rows nor recreates a deleted sample task (`OPS-03`, `OPS-05`, `HARD-02`). |
| `compose-storage` | `demo-seed` | Build a Debian-based `python:3.12-slim` Django service for `amd64` and `arm64`, initialize the database at startup, and mount SQLite on a persistent volume. Verify startup runs migrations and initializes the volume without publishing a Django host port (`OPS-01`, `OPS-03`, `OPS-05`). |
| `local-https` | `compose-storage` | Add Caddy as the local HTTPS reverse proxy using its local CA and publish only its loopback port `8443`. Verify Django receives the correct HTTPS scheme through the trusted proxy and that the public CA certificate can be exported without its private key (`OPS-01`). |
| `native-wslc` | `compose-storage`, `local-https` | Implement the approved contract extension in [ADR 0003](./docs/adr/0003-native-wsl-container-support.md): reuse the same image/settings in a native `wslc.exe` PowerShell launcher with ownership-scoped networking/volumes, readiness, literal private configuration, public-CA export, stop/restart, and confirmation-gated app-only reset. Verify actual Windows and WSLg browser workflows; WSLc is not Docker Desktop integration. Keep mirrored-network setup user-managed, preserve loopback-only publication, and do not substitute WSLg for native Linux/macOS checks (`OPS-01` through `OPS-05`, `SEC-03`). |
| `platform-owners` | None | Assign a teammate to each supported platform check: Windows, Apple Silicon macOS, and Linux. Record any unstaffed platform as a verification gap (`OPS-02`). |

## Authentication and sessions

| Task | Depends on | Deliverable and acceptance check |
| --- | --- | --- |
| `session-backend` | `django-scaffold` | Configure database-backed sessions and the `Secure`, `HttpOnly`, and `SameSite=Lax` cookie attributes. Inspect the configured session generator for the entropy requirement and verify cookie settings in a Django test (`SEC-02`, `SEC-03`). |
| `sign-in` | `session-backend` | Implement `/login/` using Django authentication and password hashing. Verify valid active credentials redirect to `/tasks/` with a fresh server-backed session, an existing anonymous ID is retired, and invalid credentials leave the visitor anonymous with the specified generic error. An already signed-in user is redirected without changing accounts or creating a new session. Check salted hash storage and correct/incorrect password verification (`FUNC-01`, `SEC-01`, `SEC-02`, `HARD-01`, `HARD-02`). |
| `root-entry` | `sign-in` | Implement navigation-only GET/HEAD `/` in `tasks/views.py` and register it in `secure_task_manager/urls.py`, per [ADR 0002](./docs/adr/0002-root-route-navigation.md). Verify `302` to `/login/` for anonymous, unknown, expired, and invalidated sessions, and `/tasks/` for authenticated sessions. Ignore `next`, preserve authenticated identity/session expiry, and reject unsupported methods without mutations. Cover these cases in `tasks/test_authentication.py` (`FUNC-01`, `HARD-03`). |
| `session-expiry` | `sign-in` | Set and enforce the fixed 30-minute deadline. Use a controlled clock to verify acceptance just before expiry and rejection at expiry, and verify normal activity and revisiting sign-in do not extend it (`SEC-05`, `FUNC-01`). |
| `session-gate` | `sign-in` | Use Django's `login_required(login_url="/login/", redirect_field_name=None)` for protected routes so denied requests redirect directly to sign-in without a `next` parameter. Using a test-only view, verify missing and unknown sessions redirect to sign-in without running the protected action. Check expired and signed-out states on finished routes in `request-guards` (`SEC-06`). |
| `sign-out` | `session-gate` | Implement POST `/logout/`. Verify the current session record is invalidated before the redirect to `/login/`, the old identifier no longer authenticates, and GET does not sign the user out (`FUNC-01`, `SEC-04`). |
| `logout-ui` | `sign-out`, `task-list` | Add a visible Sign out button in a CSRF-protected POST form targeting the named logout route in authenticated task-page navigation; reuse it for the directory when STM-07 adds that page. Do not use a GET logout link or show the control on anonymous sign-in. Verify the form is present on authenticated task pages, valid submission redirects to sign-in and invalidates the session, replay cannot access protected pages, and missing/invalid CSRF returns `403` without signing out (`FUNC-01`, `SEC-04`, `HARD-03`). |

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
| `request-guards` | `session-expiry`, `sign-out`, `task-rename`, `task-status`, `task-delete`, `account-directory` | Check the finished route contract with CSRF enforcement enabled on sign-in, sign-out, and all task mutations. Missing or invalid CSRF tokens get `403` without side effects; valid tokens permit only authorized actions. Unsupported methods cannot write. Missing, unknown, expired, and signed-out sessions redirect from protected reads and writes that pass applicable CSRF checks. Submit a stale form with a valid CSRF token and verify re-sign-in opens the list without applying the write (`SEC-06`, `HARD-03`, route contract). |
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
| `submission-package` | `handoff-evidence`, STM-10, STM-11 | Complete peer review and merge approved work into main. Verify the public GitHub repository includes runnable source, Dockerfile, Compose configuration, README with setup and demo credentials, and functional/security tests. Produce the PDF specifications document from the final agreed spec and publish the Canvas discussion post with the GitHub link. Confirm no application secrets or CA private keys are included (`DEL-01`). |

## Requirement Mapping

The listed tasks supply implementation or verification evidence; STM-10 and STM-11 consolidate the results. Evidence is planned, not yet passing.

| REQ ID | Stable ID / description | Epic items | Detailed evidence |
| --- | --- | --- | --- |
| REQ-001 | FUNC-01: Root and sign-in/out navigation | STM-03, STM-04 | `root-entry`, `sign-in`, `session-expiry`, `sign-out`, `logout-ui` |
| REQ-002 | FUNC-02: Task list and empty state | STM-05 | `task-list`, `task-create` |
| REQ-003 | FUNC-03: Task detail | STM-05 | `task-detail`, `task-list` |
| REQ-004 | FUNC-04: Create Open task | STM-05 | `task-model`, `task-create` |
| REQ-005 | FUNC-05: Rename without changing status | STM-05 | `task-rename` |
| REQ-006 | FUNC-06: Title validation | STM-05, STM-08 | `task-create`, `task-rename` |
| REQ-007 | FUNC-07: Complete and reopen | STM-05 | `task-status` |
| REQ-008 | FUNC-08: Confirm deletion | STM-05 | `task-delete` |
| REQ-009 | FUNC-09: Persist saved changes | STM-05, STM-10 | `task-persistence` |
| REQ-010 | FUNC-10: Administrator directory UI | STM-07 | `account-directory` |
| REQ-011 | OPS-01: Compose and HTTPS startup | STM-09 | `compose-storage`, `local-https`, `live-https` |
| REQ-012 | OPS-02: Three supported platforms | STM-09, STM-10 | `platform-owners`, `verify-windows`, `verify-macos`, `verify-linux` |
| REQ-013 | OPS-03: Idempotent demo seed | STM-03, STM-09 | `demo-seed`, `live-restart` |
| REQ-014 | OPS-04: Reproducible README setup | STM-09, STM-12 | `setup-readme`, `live-restart`, `handoff-evidence` |
| REQ-015 | OPS-05: Persistence across restart | STM-09 | `demo-seed`, `compose-storage`, `live-restart` |
| REQ-016 | SEC-01: Active-account authentication | STM-03, STM-11 | `sign-in` |
| REQ-017 | SEC-02: Fresh opaque session ID | STM-04, STM-11 | `session-backend`, `sign-in` |
| REQ-018 | SEC-03: Session cookie attributes | STM-04, STM-09, STM-11 | `session-backend`, `live-https` |
| REQ-019 | SEC-04: Server-side logout invalidation | STM-04, STM-11 | `sign-out`, `logout-ui`, `request-guards` |
| REQ-020 | SEC-05: Absolute 30-minute expiry | STM-04, STM-11 | `session-expiry`, `request-guards` |
| REQ-021 | SEC-06: Protected-route session checks | STM-04, STM-08, STM-11 | `session-gate`, `request-guards` |
| REQ-022 | SEC-07: Task ownership enforcement | STM-06, STM-11 | All task views and cross-account acceptance checks |
| REQ-023 | SEC-08: Read-only directory permission | STM-07, STM-11 | `directory-permission`, `account-directory` |
| REQ-024 | HARD-01: Untrusted input handling | STM-08, STM-11 | `input-review`, shared title validator |
| REQ-025 | HARD-02: Salted password hashing | STM-03, STM-11 | `sign-in`, `demo-seed`, password hash acceptance checks |
| REQ-026 | HARD-03: CSRF and safe GET behavior | STM-04, STM-08, STM-11 | `logout-ui`, `request-guards` |
| REQ-027 | DEL-01: Submission package | STM-12 | `submission-package` |
| REQ-028 | UX-01: Tailwind-default UX refresh (approved addition) | UX follow-up to STM-05/STM-07; static delivery integration depends on STM-09 | Committed compiled CSS with optional pinned contributor tooling, shared layout, responsive screens, accessible forms, and focused checks in authentication, CRUD, validation, directory, and session tests. Browser evidence and container integration must be recorded before full acceptance. |

## UX-01 implementation evidence

UX-01 is an approved follow-up to the original 12-item baseline. Local
implementation does not mark the original epic or the complete UX requirement
done. Evidence recorded on 2026-12-04:

| Check | Result |
| --- | --- |
| Existing behavior baseline | All 87 pre-change Django tests passed. |
| Clean CSS build | `npm ci` and `npm run build:css` passed with pinned dependencies; npm reported no dependency vulnerabilities. Django's `findstatic tasks/app.css` located the generated asset. |
| Committed CSS delivery | Compiled CSS is tracked with its source. Two consecutive minified builds produced identical hashes. Direct Django static discovery and all 93 tests passed without invoking Node; normal startup no longer runs a CSS build. Node/npm are optional style-contributor tools only. |
| Automated regression | `python manage.py check` passed; `python manage.py test tasks -v 1` passed all 93 tests, including new shell, form-label/error, invalid-input-retention, empty-state, and deletion-copy checks. Existing permission, CSRF, ownership, expiry, logout, and escaping checks remain passing. |
| Responsive rendering | Integrated Chromium 150 / Electron 43 on Windows: no horizontal page overflow at 320, 768, and 1,280 CSS pixels across populated list, both task statuses, create/rename, deletion confirmation, invalid creation and sign-in, directory, and empty list. Fixtures included a 1,024-character unbroken title, an invalid 1,025-character title, and a 150-character username. Inputs and buttons measured at least 44 CSS pixels high. |
| Keyboard and markup | Verified logical create-form Tab order and visible focus; keyboard-activated create, rename, complete, reopen, cancel deletion, confirm deletion, and sign out succeeded. Checked single page headings, linked help/errors, retained invalid values, blank password redisplay, and no nested forms or duplicate IDs in sampled states. |
| Rendered contrast | Sampled normal, hover, error, and badge states: minimum text contrast 6.42:1, input/button border contrast 4.76:1, and sampled focus contrast 6.83:1. These samples exceed the specified thresholds; they are not a claim of a full accessibility audit. |
| Local assets without application scripts | A disposable loopback fixture applied a test-only CSP blocking external assets/connections and all page scripts. Verified external fetch and injected inline script were blocked, local CSS loaded, and sign-in, task CRUD/status/cancellation, sign-out, and directory access worked. This fixture policy is not a production middleware change. |
| Actual 200% browser zoom | Not verified: the integrated browser did not apply browser zoom shortcuts. Viewport resizing is not counted as zoom evidence. |
| Container build and live HTTPS | Not verified: Docker/Compose and HTTPS proxy infrastructure are absent in this worktree. Browser checks used HTTP localhost with unchanged secure-cookie settings and do not satisfy HTTPS or container acceptance. Coordinate integration with STM-09. |

## Completion gate

Do not mark the epic done until all four QAS scenarios, all eight SEC requirements, supplemental hardening, functional and operational checks, and submission requirements have passing evidence. All 12 STM items must be complete, peer-reviewed, documented, and merged into main. The public repository, PDF specifications document, and Canvas link must be ready for submission and Part 2 adversarial testing.
