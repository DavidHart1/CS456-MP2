# Specification: Secure Task Manager

See [INTENT.md](./INTENT.md) for scope and [PLAN.md](./PLAN.md) for implementation order.

## Project information

| Field | Value |
| --- | --- |
| Epic | Secure Task Manager |
| Course | CS456 - Modern Cybersecurity |
| Project | Mini Group Project 2 - Part 1 (Blue Team) |
| Priority | High |
| Status | To Do |
| Assignee | Project Team |

## Scope Baseline

Design, develop, and test a secure task management web application implementing authentication, server-side session management, and role-based access control. The application must be cross-platform and prepared for adversarial security testing in Part 2.

This specification combines the restored committed behavior with the team's agreed epic. All 12 STM work items are in scope. Existing `FUNC`, `OPS`, `SEC`, and `HARD` IDs remain stable; the requirement index below adds `REQ` aliases for plan traceability.

Public registration, password reset, task sharing, account administration, public deployment, and performing Part 2 activities remain out of scope. Preparation for Part 2, including a runnable application and documented demo account/password-configuration instructions, is in scope.

### Proposed technology stack

| Component | Technology |
| --- | --- |
| Development OS | Windows, macOS, Linux |
| Runtime OS | Debian-based Linux |
| Programming language | Python 3.12 |
| Backend | Django |
| Frontend | HTML, CSS, JavaScript |
| Database | SQLite |
| Session storage | Django database-backed sessions |
| Containerization | Docker Compose |
| Docker image | `python:3.12-slim` |
| Reverse proxy | Caddy |
| Communication | HTTPS/TLS |
| Security testing | Kali Linux |
| Version control | Git/GitHub |
| Local URL | `https://localhost:8443` |

### Assumptions retained from the committed specification

- Tasks contain only an owner, title, and `Open`/`Done` status. No sharing or owner reassignment is introduced.
- The account directory is read-only and displays usernames and roles only; administrators still cannot access other users' tasks.
- Demo initialization includes a sample task for each standard user. Demo accounts are for local coursework testing, not production use. Configure their initial password privately through `DJANGO_DEMO_PASSWORD`; do not publish its value.
- HTTPS uses Caddy's local CA; reviewers trust its public certificate through the documented platform-specific steps. Application secrets and CA private keys are not published.

## User Scenarios & Testing

### US1: Authenticate and end a session (P1)

Authentication establishes the identity used by every protected operation. Given an anonymous visitor, valid active-account credentials open that account's task list; invalid credentials leave the visitor anonymous with a generic error. Given a signed-in user, logout or the fixed 30-minute deadline prevents the old session from authorizing further protected requests. Verify independently using the sign-in, logout, and session acceptance checks.

### US2: Manage only personal tasks (P1)

Given a signed-in user, creating, viewing, renaming, completing, reopening, and deleting their own tasks succeeds and persists. Given another account's task ID, reads and writes return `404` without disclosure or changes, including when the requester is an administrator. Verify independently with two standard accounts and an administrator.

### US3: View the administrator directory (P2)

Given an administrator, opening the directory displays usernames and roles without account-editing actions. Given a standard user requesting the same page directly, access returns `403`. Verify independently with both roles.

### US4: Start and review the application (P1)

Given a clean supported development platform, following the README starts the HTTPS application and seeds three usable demo accounts. Given edited demo data, restarting while retaining volumes preserves it. Verify the setup and restart checks on the supported platforms; record unavailable platform checks as gaps, not passes.

Edge cases include blank or oversized titles, malformed task IDs, unsupported statuses and HTTP methods, missing or invalid CSRF tokens, stale forms after expiry, repeated initialization, and attempted cross-account access. The acceptance tables below define their expected results.

## Requirements

### Application behavior

| Actor | Allowed actions |
| --- | --- |
| Anonymous visitor | View and submit the sign-in form. |
| Standard user | Sign out; list, view, create, rename, complete, reopen, and delete their own tasks. |
| Administrator | Manage their own tasks and view a read-only account directory. They cannot access other users' tasks. |

A task has an ID, an owner, a title, and a status (`Open` or `Done`). The server sets the owner from the authenticated account at creation and does not allow reassignment. The directory displays usernames and roles only. Do not expose Django's general-purpose admin site as the directory.

### Route and permission contract

| Route | Method | Access | Success behavior |
| --- | --- | --- | --- |
| `/` | GET / HEAD | Anyone | Return `302` to `/tasks/` for an authenticated session, otherwise `/login/`. Ignore `next`; do not create or renew an authenticated session or mutate application data. |
| `/login/` | GET | Anyone | Show the sign-in form to anonymous visitors; redirect signed-in users to `/tasks/`. |
| `/login/` | POST | Anyone | On valid sign-in, redirect to `/tasks/`. If already signed in, redirect there without changing the account or resetting session expiry. |
| `/logout/` | POST | Signed-in user | Invalidate the current session and redirect to `/login/`. |
| `/tasks/` | GET | Signed-in user | Show the user's task list. |
| `/tasks/new/` | GET / POST | Signed-in user | GET shows the creation form; a valid POST creates a task and redirects to `/tasks/`. |
| `/tasks/<id>/` | GET | Task owner | Show the task detail page. |
| `/tasks/<id>/edit/` | GET / POST | Task owner | GET shows the rename form; a valid POST saves the title and redirects to the task detail page. |
| `/tasks/<id>/status/` | POST | Task owner | Set the requested status (`Open` or `Done`) and redirect to the task detail page. |
| `/tasks/<id>/delete/` | GET / POST | Task owner | GET shows confirmation without changing data. Cancel returns to the detail page. The confirmation POST deletes the task and redirects to `/tasks/`. |
| `/accounts/` | GET | Signed-in user with the directory permission | Show the read-only account directory. |

- Use a dedicated Django permission for the account directory. Grant it to the app's administrator role without requiring Django staff or superuser privileges. It does not bypass task ownership.
- Reject unsupported methods with `405` for authorized requests to a matched route, subject to CSRF checks where applicable. In particular, GET must not sign a user out, change task status, or confirm deletion.
- Authenticated task pages expose a visible Sign out button in a CSRF-protected POST form targeting `/logout/`, not a GET link. Keep it separate from task mutation forms, including on validation errors and the empty task list. Submitting it signs out without saving unsaved task edits.
- If a session expires while a form is open, a submission that passes CSRF checks redirects to sign-in without changing task data. Signing in again opens the task list; the original submission is not replayed. A submission that fails CSRF checks instead returns `403`.
- The root route is navigation only, not a sign-in or mutation endpoint. Unknown, expired, and invalidated sessions follow its anonymous redirect. Other methods return `405`, subject to applicable CSRF checks. See [ADR 0002](./docs/adr/0002-root-route-navigation.md).

### Functional requirements and acceptance checks

| ID | Requirement | Acceptance check |
| --- | --- | --- |
| FUNC-01 | Opening `/` shall redirect anonymous visitors to sign-in and authenticated users to their task list. Successful sign-in from the sign-in page shall open the user's task list. Signing out from the app shall return the user to the sign-in page. | Check root GET/HEAD redirects for anonymous, authenticated, unknown, expired, and invalidated sessions. Verify supplied `next` values are ignored, authenticated root visits preserve identity and expiry, and unsupported methods cannot mutate data. Sign in with `user1` and verify the task list opens. While still signed in, revisit sign-in and verify the redirect and unchanged session deadline. Sign out and verify the sign-in page opens. |
| FUNC-02 | The task list shall show the title and status of each task. If there are no tasks, it shall show an empty-state message. The create action shall be available in either case. | Open the list with one `Open` and one `Done` task and verify both titles and statuses. Repeat with no tasks and verify the empty message and create action. |
| FUNC-03 | A user shall be able to open an individual task from the list and see its title and status. | Select a task and verify its detail page matches the selected task. |
| FUNC-04 | Creating a task shall require only a title and shall set its initial status to `Open`. | Submit a valid title and verify exactly one new `Open` task appears in the list. |
| FUNC-05 | Renaming a task shall update its title without changing its status. Tasks can be renamed in either status. | Rename an `Open` task and a `Done` task. Reload each and verify only the title changed. |
| FUNC-06 | On creation and rename, the server shall trim surrounding whitespace and require a title of 1 to 1,024 characters inclusive after trimming. Invalid input shall show a title error and leave stored tasks unchanged. | For both forms, verify a padded valid title is saved trimmed and a 1,024-character title is accepted. Verify empty input, whitespace-only input, and a 1,025-character title show a title error and do not create or alter a record. |
| FUNC-07 | A user shall be able to mark an `Open` task `Done` and reopen a `Done` task as `Open`. Changing status shall not change the title. | Complete a task, reload and verify `Done`, then reopen it, reload and verify `Open`. Check the title after both transitions. |
| FUNC-08 | Selecting Delete shall ask for confirmation before removing the task. Canceling shall leave the task unchanged; confirming shall permanently remove it. | Open confirmation and verify the task still exists. Cancel and verify it is unchanged. Repeat and confirm; verify it is absent from the list and storage. |
| FUNC-09 | Saved task changes shall persist when a user reloads the page or signs out and signs back in. | Create, rename, and complete a task, and delete a separate task. Reload, then sign out and back in. Verify the saved title and status remain and the deleted task does not reappear. |
| FUNC-10 | Administrators shall be able to open the account directory from the signed-in UI. The directory shall show each account's username and role. | Sign in as `admin`, follow the directory link, and verify that `user1` and `user2` are shown as standard users and `admin` is shown as an administrator. |

### UX requirement (approved for implementation)

**UX-01 / REQ-028: Consistent, usable interface with Tailwind CSS defaults**

The application shall present its existing workflows through a consistent, responsive, accessible interface built with Tailwind CSS utilities and its default theme (colors, spacing, typography, breakpoints, borders, and shadows). The goal is to make navigation, task status, form errors, and available actions easy to understand without introducing a custom design system or changing application behavior.

"Tailwind defaults" means using Tailwind's built-in design tokens through explicit utility classes, not leaving HTML unstyled or adopting a prebuilt component library. Use the following visual baseline:

- **Palette:** `slate-50` page backgrounds, white content surfaces, `slate-900` primary text, and `slate-600` secondary text. Primary actions use `blue-700` with white text; destructive actions use `red-700` with white text. Hover states use the corresponding `800` shade. Error text uses `red-700`. All combinations remain subject to the contrast checks below.
- **Layout:** Center page content in a full-width container capped at `max-w-5xl`, with `px-4` horizontal padding increasing to `sm:px-6`, and `py-8` vertical padding. Center sign-in, creation, and rename forms within `max-w-md`. Use white surfaces with `p-6`, `rounded-lg`, and `shadow-sm`, and consistent `space-y-6` spacing between major content groups.
- **Controls:** Use consistent `rounded-md` inputs and buttons, with a minimum height of `min-h-11` (44 CSS pixels). Buttons use `px-4 py-2`. Inputs have a visible border; interactive controls have visible hover and keyboard-focus states. Use a two-pixel focus outline with offset, ensuring the rendered indicator meets the contrast requirement.
- **Hierarchy:** Use one visually dominant primary action per screen: Sign in, Create New Task, Create Task, Save Changes, Complete Task/Reopen Task, or Confirm Delete, as applicable. Navigation and secondary actions use less prominent text or outlined styles. On task details, Delete Task is a secondary destructive link; the filled destructive button appears only on confirmation. The read-only directory does not need a primary action.
- **Status:** Render `Open` and `Done` as text badges using `rounded-full px-2 py-1 text-sm font-medium`; use `slate-100`/`slate-700` for Open and `green-100`/`green-800` for Done. Keep the text labels visible so color is supplementary.

This requirement covers sign-in, the task list (including its empty state), task details, task creation and rename (including validation errors), deletion confirmation, the administrator account directory, and shared authenticated navigation. Approved for implementation as a UX addition to the original 12-item baseline; approval does not claim implementation or acceptance completion.

See [ADR 0004](./docs/adr/0004-tailwind-css-presentation.md) for the frontend and asset-delivery decision.

| Area | Requirement and acceptance check |
| --- | --- |
| Shared design | Use a shared Django page layout with consistent content width, spacing, headings, navigation, form controls, and primary, secondary, and destructive action styles. Follow the visual baseline above using Tailwind's default theme rather than custom theme tokens, fonts, a component library, or bespoke branding. Review every in-scope screen against the stated palette, layout, control sizing and states, action hierarchy, and status badges. |
| Navigation and actions | Show the signed-in username, a My Tasks link, and Sign out on authenticated screens; show the directory link only to accounts with its existing permission. Keep Create New Task visible on populated and empty lists. Distinguish the primary action from secondary navigation and destructive deletion; use action-specific headings and submit labels for creation and rename. Verify the complete workflow without relying on browser Back. |
| Task readability and deletion | Display task status using the labeled badges specified above. Long titles, including a 1,024-character unbroken title, shall wrap without obscuring actions. The empty state shall explain that there are no tasks and point to creation. Deletion confirmation shall identify the task, explain that deletion is permanent, and provide clearly distinct Cancel and Confirm Delete actions. |
| Forms and errors | Give each input a visible, programmatically associated label. Display title length guidance and associate validation errors with the affected input; retain the submitted title after invalid creation or rename. Keep authentication errors generic and visible, and never redisplay a submitted password. Verify invalid sign-in, blank and oversized titles, and correction followed by successful submission. |
| Responsive layout | Include viewport metadata and keep content and controls usable at viewport widths of 320, 768, and 1,280 CSS pixels, plus desktop browser zoom at 200%. Navigation and action groups shall wrap or stack; text and controls shall not overlap, clip, or require horizontal page scrolling. Check all in-scope screens, including long titles and usernames, errors, empty lists, and the directory. |
| Accessibility | Use semantic navigation, a main landmark, and one descriptive page-level heading. All actions shall work by keyboard with logical focus order and visible focus indicators. Do not convey status, errors, or destructive meaning by color alone. Meet WCAG 2.2 AA contrast thresholds: at least 4.5:1 for normal text, 3:1 for large text, and 3:1 for required control boundaries and focus indicators against adjacent colors. Check keyboard operation, labels/error associations, and actual rendered contrast; Tailwind defaults alone do not establish compliance. |
| Asset delivery and documentation | Compile Tailwind into locally served static CSS and commit the stylesheet with its source. Normal Django startup and container builds shall use the committed CSS without requiring Node.js or npm. Contributors changing styles shall regenerate and commit the CSS using the documented pinned tooling. Do not rely on a browser/CDN runtime, external fonts, or third-party asset requests. Verify a clean checkout discovers the committed asset and styling works with external network requests blocked after startup. |
| Behavior preservation and evidence | Retain server-rendered Django forms, template escaping, existing routes and redirects, permission checks, ownership rules, and CSRF-protected POST mutations. Keep Sign out separate from task forms and preserve deletion confirmation. No new JavaScript shall be required for existing workflows. Run the existing functional and security tests, add focused tests for new template behavior, and record browser, viewport, keyboard, and contrast results for the checks above. Unperformed checks remain verification gaps. |

**Out of scope:** New task features, search/filtering/sorting, changes to authentication or session policy, account administration, a frontend framework migration, dark mode, custom branding, and redesigning Django-generated error pages.

### Architecture and local setup

- Use server-rendered Django and SQLite for application data and database-backed sessions. Use Django's password hashing and CSRF protection.
- Use Python 3.12 and the Debian-based `python:3.12-slim` image for the Django service, with HTML, CSS, and JavaScript for the frontend and Caddy as the HTTPS reverse proxy. Development hosts are Windows, macOS, and Linux; containers run Linux.
- Use POST for sign-in submission, sign-out, and task mutations. GET requests do not perform those actions. Requests missing a valid CSRF token receive `403` where CSRF applies; authorization responses below assume applicable CSRF checks pass.
- Start with `docker compose up --build` and open `https://localhost:8443`. Use multi-architecture images and publish only the HTTPS proxy on loopback; do not expose Django directly to the host. Document the one-time local CA trust step for Windows, macOS, and Linux.
- Also support native Microsoft WSL containers (`wslc.exe`) without Docker Desktop, using the same application image and HTTPS/security/storage contracts through a PowerShell launcher. Verify both Windows and WSLg Linux browsers. WSLg localhost access requires verified compatible networking (mirrored mode passed transport probes); do not change global networking or widen loopback publication automatically. This user-approved extension to the original contract is recorded in [ADR 0003](./docs/adr/0003-native-wsl-container-support.md). It extends OPS-02/REQ-012 without replacing the Compose baseline or native macOS/Linux checks.
- Seed `user1` and `user2` as standard users and `admin` as an administrator. Give each standard user a sample task. List the demo usernames and instructions for setting `DJANGO_DEMO_PASSWORD` in the README, not the configured password value. Require a nonempty password on first initialization with no hardcoded fallback. Keep passwords, application secrets, and local CA private keys out of source control.
- Store SQLite in a persistent Compose volume. Seed sample tasks only on first initialization of the demo database. Normal startup must not restore a deleted sample task or overwrite a renamed or completed sample task.

### Operational requirements and acceptance checks

| ID | Requirement | Acceptance check |
| --- | --- | --- |
| OPS-01 | `docker compose up --build` shall initialize the app from a clean setup without a separately installed database. After the documented local CA trust step, the app shall be reachable at `https://localhost:8443`. Only the HTTPS proxy shall publish a host port, bound to loopback. | Follow the README on a clean setup and verify the exact URL loads without bypassing a certificate warning. Inspect the running Compose port bindings to verify that only the proxy is published and Django has no host port. |
| OPS-02 | The documented setup shall work on Windows, macOS (including Apple Silicon), and Linux without platform-specific changes to application files. | On each target platform, follow the same startup workflow and the applicable CA trust steps, then sign in and open a task. Record the actual result per platform. |
| OPS-03 | A clean setup shall seed all three demo accounts and a sample task for each standard user. Normal startup against the same database shall not duplicate seeded records. | Sign in as all three documented accounts, verify the roles and sample tasks, and restart against the same database. Verify no seeded users or tasks are duplicated. |
| OPS-04 | The README shall list prerequisites, the startup command, exact URL and port, CA trust steps, demo usernames and private password-configuration instructions, the test command, and how to reset demo data. | Have a teammate use only the README to configure a private demo password, start the app, sign in, and run the acceptance suite. On a disposable setup, follow the documented reset and verify it restores the initial demo state. The instructions must warn that resetting removes local app data. |
| OPS-05 | Task data shall survive a normal Compose restart or stop and start that retains the data volume. Startup shall not restore deleted sample tasks or undo changes to them. | Delete one sample task, rename and complete the other, and create a new task. Stop and start the app without removing volumes. Verify the deleted task stays deleted, the edited task keeps its title and status, and the new task still exists. |

## Quality Attribute Scenarios

### QAS 1: Secure sign-in

| QAS Component | Description |
| --- | --- |
| Source | Anonymous visitor using a browser. |
| Stimulus | Submits valid or invalid credentials, with or without an existing anonymous session. |
| Environment | Local app running over HTTPS. |
| Artifact | Sign-in view, server-side session store, and session cookie. |
| Response | Valid credentials for an active account establish a fresh authenticated session. Invalid credentials leave the visitor anonymous. |
| Response Measure | Valid credentials create a new server-side session for the correct account. Any prior anonymous identifier is retired. Unknown usernames and wrong passwords produce the same visible error. The session cookie has all required flags. |

### QAS 2: Session expiry and sign-out

| QAS Component | Description |
| --- | --- |
| Source | Signed-in user and their browser. |
| Stimulus | The user signs out, or the browser requests a protected route at or after session expiry. |
| Environment | Normal HTTPS operation; expiry is based on the server clock. |
| Artifact | Sign-out view, server-side session record, and protected routes. |
| Response | Sign-out invalidates the current session. Protected routes treat requests without a valid session as anonymous. |
| Response Measure | The old identifier no longer authorizes requests after sign-out completes. An otherwise valid session works just before 30 minutes and is rejected at exactly 30 minutes after sign-in. Denied requests redirect to sign-in without disclosing private data or changing task or account records. |

### QAS 3: Task ownership

| QAS Component | Description |
| --- | --- |
| Source | Signed-in standard user or administrator. |
| Stimulus | Lists tasks or requests to view or change a specific task. |
| Environment | Multiple accounts have tasks; the requester has a valid session. |
| Artifact | Task views and task records. |
| Response | The app scopes every task operation to the signed-in account, regardless of role. |
| Response Measure | Lists contain only the requester's tasks. Requests for another account's task return the same `404` as requests for a nonexistent task, without disclosing or changing the record. |

### QAS 4: Administrator-only directory

| QAS Component | Description |
| --- | --- |
| Source | Signed-in standard user or administrator. |
| Stimulus | Requests the account directory directly. |
| Environment | Both roles have valid sessions. |
| Artifact | Directory view and its server-side role check. |
| Response | Only administrators can view the read-only directory. |
| Response Measure | Administrators receive `200` with usernames and roles only. Standard users receive `403` without directory contents. |

## Security requirements and acceptance checks

| ID | QAS | Requirement | Acceptance check |
| --- | --- | --- | --- |
| SEC-01 | 1 | Sign-in shall authenticate only valid credentials for an active account. An unknown username and a wrong password shall produce the same visible error. | Check valid, unknown-user, wrong-password, and inactive-account cases. Only the valid active account gets an authenticated session. |
| SEC-02 | 1 | Successful sign-in from an anonymous state shall issue a fresh, opaque, server-backed session identifier with at least 128 bits of cryptographic entropy and retire any prior anonymous identifier. | Inspect the configured generator's entropy; verify rotation, server-side storage, and retirement using a test session. |
| SEC-03 | 1 | The session cookie shall be marked `Secure`, `HttpOnly`, and `SameSite=Lax`. | Inspect the session cookie's `Set-Cookie` attributes on the running HTTPS app. |
| SEC-04 | 2 | Sign-out shall invalidate the current session server-side before returning a successful response. | Confirm the session record is removed and its old identifier no longer authorizes a protected request. |
| SEC-05 | 2 | An authenticated session shall expire 30 minutes after sign-in, based on the server clock. Activity shall not extend the deadline. | Use a controlled clock to check just before and exactly at expiry, including activity between sign-in and expiry. Do not rely on the browser dropping the cookie as evidence of server enforcement. |
| SEC-06 | 2 | Protected routes shall return a `302` redirect to sign-in for a missing, unknown, expired, or invalidated session without disclosing private data or changing task or account records. | Check each session state against protected reads and writes. Supply valid CSRF tokens when applicable. For an expired session, submit a previously opened form, sign in again, and verify the app opens the task list and the write was never applied. |
| SEC-07 | 3 | Every task operation shall be scoped to the session's account. Requests for non-owned tasks shall return `404` without disclosing or modifying the task, including requests from administrators. | Verify owner success, filtered lists, and denied reads and writes for both another standard user and an administrator. Verify creation uses the session account as owner and edit cannot reassign it. |
| SEC-08 | 4 | The directory shall return `200` to administrators and `403` to signed-in standard users. It shall show only usernames and roles and expose no account mutations. | Request the directory directly as both roles. Verify the response contents and that no directory endpoint accepts an account mutation. |

### Supplemental hardening requirements

These requirements are in addition to the eight QAS-derived requirements above. Password hashing and CSRF protection are explicit epic acceptance criteria, not replacements for any `SEC-01` through `SEC-08` requirement.

| ID | Requirement | Acceptance check |
| --- | --- | --- |
| HARD-01 | The server shall treat all client-provided input as untrusted. Validate every application input used from forms, URL paths, and query parameters against its field rules before acting on it. Reject invalid values without changing task or account data. Apply only field-specific normalization (such as title trimming in `FUNC-06`); do not rewrite passwords. Render user text with context-appropriate escaping and pass user values to database queries through Django's ORM or bound parameters. | Submit an invalid task ID and an unsupported status; verify rejection and unchanged records. Use the `FUNC-06` cases for title validation. Save `<b>Review</b>` as a title and verify it displays literally, not as bold text. Inspect templates and queries for escaping and parameter binding. |
| HARD-02 | All account passwords, including seeded demo passwords, shall be stored using Django's supported salted password hashing, never as plaintext or reversible encryption. | Verify stored values differ from supplied passwords and are recognized by Django's password hasher. Verify correct passwords authenticate and incorrect passwords do not. Verify identical passwords on separate accounts produce independently salted hashes. |
| HARD-03 | Sign-in, sign-out, and all task mutations shall enforce Django CSRF protection. GET requests shall not change application data or authentication state. | With CSRF enforcement enabled, submit each POST action with missing, invalid, and valid tokens. Missing or invalid tokens return `403` without side effects; valid tokens permit only otherwise authorized actions. Verify GET does not sign out or mutate tasks. |

### Submission requirements

| ID | Requirement | Acceptance check |
| --- | --- | --- |
| DEL-01 | The team shall submit a public GitHub repository containing runnable source, Dockerfile and Compose configuration, README setup instructions with demo usernames and private password configuration, and functional and security tests; also provide the PDF specifications document and a Canvas discussion post linking the repository. | A teammate verifies repository visibility and contents, follows the README from a clean setup, checks that the PDF matches the final specification, and verifies the Canvas post contains the correct GitHub link. Confirm configured passwords, application secrets, and CA private keys are excluded. |

### Key entities

- **Account:** Authenticated identity with username, hashed password, active state, and standard-user or administrator role.
- **Task:** ID, owning account, title, and `Open` or `Done` status.
- **Session:** Opaque identifier backed by server-side storage, associated account, and fixed authentication expiry deadline.

### Requirement index

`REQ` IDs are aliases, not additional behavior. Use either stable ID in test evidence and this mapping when planning.

| REQ ID | Existing requirement ID |
| --- | --- |
| REQ-001 | FUNC-01 |
| REQ-002 | FUNC-02 |
| REQ-003 | FUNC-03 |
| REQ-004 | FUNC-04 |
| REQ-005 | FUNC-05 |
| REQ-006 | FUNC-06 |
| REQ-007 | FUNC-07 |
| REQ-008 | FUNC-08 |
| REQ-009 | FUNC-09 |
| REQ-010 | FUNC-10 |
| REQ-011 | OPS-01 |
| REQ-012 | OPS-02 |
| REQ-013 | OPS-03 |
| REQ-014 | OPS-04 |
| REQ-015 | OPS-05 |
| REQ-016 | SEC-01 |
| REQ-017 | SEC-02 |
| REQ-018 | SEC-03 |
| REQ-019 | SEC-04 |
| REQ-020 | SEC-05 |
| REQ-021 | SEC-06 |
| REQ-022 | SEC-07 |
| REQ-023 | SEC-08 |
| REQ-024 | HARD-01 |
| REQ-025 | HARD-02 |
| REQ-026 | HARD-03 |
| REQ-027 | DEL-01 |
| REQ-028 | UX-01 |

## Success Criteria

| Outcome | Required evidence |
| --- | --- |
| Four QAS scenarios and all eight security requirements are documented and satisfied. | QAS 1-4 and SEC-01 through SEC-08 each map to passing acceptance evidence. |
| Passwords are securely hashed; login regenerates the session identifier; cookies use Secure, HttpOnly, and SameSite=Lax. | Passing HARD-02, SEC-02, and SEC-03 checks, including the live HTTPS cookie inspection. |
| Sessions expire exactly 30 minutes after authentication without activity extending them; logout invalidates the server-side session. | Passing boundary-clock and old-identifier replay checks for SEC-04 through SEC-06. |
| Users access only their own tasks; administrator permissions are enforced; input validation and CSRF protection work. | Passing functional workflow, cross-account, directory, input-boundary, and CSRF checks. |
| Records persist across container restarts and exactly three demo accounts are seeded automatically on clean initialization. | Passing OPS-03 and OPS-05 checks with unchanged records on repeated startup. |
| Windows, macOS, and Linux support is demonstrated; the documented startup command and HTTPS setup work. | Recorded clean-setup results for all three platforms, OPS-01 and OPS-02, and a teammate's README-only walkthrough. |
| All functional and security acceptance tests pass. | Test results indexed to every requirement, with no failed checks or unverified required platform checks counted as passed. |
| Every submission deliverable is ready. | Passing DEL-01 review, including the PDF and Canvas repository link. |

## Definition of Done

All requirements are implemented, tested, peer-reviewed, documented, and merged into the main branch. The application is ready for Part 1 submission and adversarial security testing in Part 2. This document defines planned acceptance criteria; its To Do status does not claim implementation or test completion.
