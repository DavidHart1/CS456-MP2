# Specification: Secure Task Manager

See [INTENT.md](./INTENT.md) for scope and [PLAN.md](./PLAN.md) for implementation order.

## Application behavior

| Actor | Allowed actions |
| --- | --- |
| Anonymous visitor | View and submit the sign-in form. |
| Standard user | Sign out; list, view, create, rename, complete, reopen, and delete their own tasks. |
| Administrator | Manage their own tasks and view a read-only account directory. They cannot access other users' tasks. |

A task has an ID, an owner, a title, and a status (`Open` or `Done`). The server sets the owner from the authenticated account at creation and does not allow reassignment. The directory displays usernames and roles only. Do not expose Django's general-purpose admin site as the directory.

### Route and permission contract

| Route | Method | Access | Success behavior |
| --- | --- | --- | --- |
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
- If a session expires while a form is open, a submission that passes CSRF checks redirects to sign-in without changing task data. Signing in again opens the task list; the original submission is not replayed. A submission that fails CSRF checks instead returns `403`.

### Functional requirements and acceptance checks

| ID | Requirement | Acceptance check |
| --- | --- | --- |
| FUNC-01 | Successful sign-in from the sign-in page shall open the user's task list. Signing out from the app shall return the user to the sign-in page. | Sign in with `user1` and verify the task list opens. While still signed in, revisit sign-in and verify the redirect and unchanged session deadline. Sign out and verify the sign-in page opens. |
| FUNC-02 | The task list shall show the title and status of each task. If there are no tasks, it shall show an empty-state message. The create action shall be available in either case. | Open the list with one `Open` and one `Done` task and verify both titles and statuses. Repeat with no tasks and verify the empty message and create action. |
| FUNC-03 | A user shall be able to open an individual task from the list and see its title and status. | Select a task and verify its detail page matches the selected task. |
| FUNC-04 | Creating a task shall require only a title and shall set its initial status to `Open`. | Submit a valid title and verify exactly one new `Open` task appears in the list. |
| FUNC-05 | Renaming a task shall update its title without changing its status. Tasks can be renamed in either status. | Rename an `Open` task and a `Done` task. Reload each and verify only the title changed. |
| FUNC-06 | On creation and rename, the server shall trim surrounding whitespace and require a title of 1 to 1,024 characters inclusive after trimming. Invalid input shall show a title error and leave stored tasks unchanged. | For both forms, verify a padded valid title is saved trimmed and a 1,024-character title is accepted. Verify empty input, whitespace-only input, and a 1,025-character title show a title error and do not create or alter a record. |
| FUNC-07 | A user shall be able to mark an `Open` task `Done` and reopen a `Done` task as `Open`. Changing status shall not change the title. | Complete a task, reload and verify `Done`, then reopen it, reload and verify `Open`. Check the title after both transitions. |
| FUNC-08 | Selecting Delete shall ask for confirmation before removing the task. Canceling shall leave the task unchanged; confirming shall permanently remove it. | Open confirmation and verify the task still exists. Cancel and verify it is unchanged. Repeat and confirm; verify it is absent from the list and storage. |
| FUNC-09 | Saved task changes shall persist when a user reloads the page or signs out and signs back in. | Create, rename, and complete a task, and delete a separate task. Reload, then sign out and back in. Verify the saved title and status remain and the deleted task does not reappear. |
| FUNC-10 | Administrators shall be able to open the account directory from the signed-in UI. The directory shall show each account's username and role. | Sign in as `admin`, follow the directory link, and verify that `user1` and `user2` are shown as standard users and `admin` is shown as an administrator. |

### Architecture and local setup

- Use server-rendered Django and SQLite for application data and database-backed sessions. Use Django's password hashing and CSRF protection.
- Use POST for sign-in submission, sign-out, and task mutations. GET requests do not perform those actions. Requests missing a valid CSRF token receive `403` where CSRF applies; authorization responses below assume applicable CSRF checks pass.
- Start with `docker compose up --build` and open `https://localhost:8443`. Use multi-architecture images and publish only the HTTPS proxy on loopback; do not expose Django directly to the host. Document the one-time local CA trust step for Windows, macOS, and Linux.
- Seed `user1` and `user2` as standard users and `admin` as an administrator. Give each standard user a sample task. List the exact demo credentials in the README. Keep application secrets and local CA private keys out of source control.
- Store SQLite in a persistent Compose volume. Seed sample tasks only on first initialization of the demo database. Normal startup must not restore a deleted sample task or overwrite a renamed or completed sample task.

### Operational requirements and acceptance checks

| ID | Requirement | Acceptance check |
| --- | --- | --- |
| OPS-01 | `docker compose up --build` shall initialize the app from a clean setup without a separately installed database. After the documented local CA trust step, the app shall be reachable at `https://localhost:8443`. Only the HTTPS proxy shall publish a host port, bound to loopback. | Follow the README on a clean setup and verify the exact URL loads without bypassing a certificate warning. Inspect the running Compose port bindings to verify that only the proxy is published and Django has no host port. |
| OPS-02 | The documented setup shall work on Windows, macOS (including Apple Silicon), and Linux without platform-specific changes to application files. | On each target platform, follow the same startup workflow and the applicable CA trust steps, then sign in and open a task. Record the actual result per platform. |
| OPS-03 | A clean setup shall seed all three demo accounts and a sample task for each standard user. Normal startup against the same database shall not duplicate seeded records. | Sign in as all three documented accounts, verify the roles and sample tasks, and restart against the same database. Verify no seeded users or tasks are duplicated. |
| OPS-04 | The README shall list prerequisites, the startup command, exact URL and port, CA trust steps, exact demo credentials, the test command, and how to reset demo data. | Have a teammate use only the README to start the app, sign in, and run the acceptance suite. On a disposable setup, follow the documented reset and verify it restores the initial demo state. The instructions must warn that resetting removes local app data. |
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

### Supplemental hardening requirement

This requirement is in addition to the eight QAS-derived requirements above.

| ID | Requirement | Acceptance check |
| --- | --- | --- |
| HARD-01 | The server shall treat all client-provided input as untrusted. Validate every application input used from forms, URL paths, and query parameters against its field rules before acting on it. Reject invalid values without changing task or account data. Apply only field-specific normalization (such as title trimming in `FUNC-06`); do not rewrite passwords. Render user text with context-appropriate escaping and pass user values to database queries through Django's ORM or bound parameters. | Submit an invalid task ID and an unsupported status; verify rejection and unchanged records. Use the `FUNC-06` cases for title validation. Save `<b>Review</b>` as a title and verify it displays literally, not as bold text. Inspect templates and queries for escaping and parameter binding. |
