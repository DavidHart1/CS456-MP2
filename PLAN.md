# Implementation Plan: Secure Task Manager

Read [INTENT.md](./INTENT.md) and [SPEC.md](./SPEC.md) before implementing. Use the requirement IDs from the spec in tests or in a test index so reviewers can find the evidence for each requirement.

## 1. Establish local setup

**Depends on:** None.

- Scaffold Django with SQLite. Add migrations and repeatable seeding for the three demo accounts and sample tasks. Restarting should not duplicate the seed data.
- Add Docker Compose and a local HTTPS proxy. Use images that support `amd64` and `arm64`, and make sure only the HTTPS proxy is reachable via the host's loopback interface.
- Start the README with prerequisites, the startup command, the exact URL, local CA trust steps, and demo credentials. Document how to trust the public CA certificate without distributing its private key.

**Exit:** Verify the clean setup and seed behavior against `OPS-01` and `OPS-03` on the development platform. The full platform check is part of milestone 4.

## 2. Implement authentication and sessions

**Depends on:** 1.

- Add sign-in and POST sign-out using Django's auth and database-backed session tooling. Confirm the configured session generator and rotation behavior meet `SEC-02`.
- Configure the cookie attributes. Set an absolute expiration timestamp at sign-in; do not use a sliding timeout. Ensure session validation enforces expiry on the server.
- Define the shared sign-in requirement for protected routes. Keep CSRF protection enabled and apply `HARD-01` to sign-in inputs.

**Exit:** `SEC-01` through `SEC-05` pass against the session flow, using a minimal protected view if the task views are not ready. Inspect cookie flags over HTTPS.

## 3. Implement protected features

**Depends on:** 1 to start. Integration and exit also depend on 2.

- Add the task model, forms, templates, and views for list, detail, creation, rename, status changes in both directions, and confirmed deletion. Apply the same title validation to creation and rename.
- Apply `HARD-01` to the protected features: validate inputs on the server, escape user text in templates, and use parameterized database queries.
- Take ownership from the signed-in account, scope lookups by owner, and run mutations only after the server-side checks pass.
- Add a read-only account directory with an explicit administrator permission check. Keep it separate from Django's built-in admin site.
- Connect all protected routes to real session validation. Test both direct requests and normal UI actions; hiding a link does not enforce authorization.

**Exit:** `FUNC-01` through `FUNC-10`, `SEC-06` through `SEC-08`, and `HARD-01` pass on the finished routes. Verify the title length boundary, invalid forms, both status transitions, cancel and confirm deletion, and persistence across sign-ins. Denied writes leave task and account records unchanged.

## 4. Verify and hand off

**Depends on:** 2 and 3.

- Run the full acceptance suite. Record the check and its result for every requirement, including the session expiry boundary, HTTPS cookie attributes, and input handling.
- Have teammates follow the README from a clean setup on Windows, macOS (including Apple Silicon), and Linux for `OPS-02`. Record actual results; report any unverified platform explicitly rather than marking it as passed.
- For `OPS-04`, have a teammate use only the README to start the app, sign in, and run the acceptance suite.

**Exit:** Every requirement has passing evidence, and another teammate can start and verify the app without relying on undocumented setup. Record platform verification gaps before marking the handoff complete.
