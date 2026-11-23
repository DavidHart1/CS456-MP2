# Intent: Secure Task Manager

**Project:** CS456 Mini Group Project 2, Part 1 (blue team)

## Goal

Build a small, locally runnable task manager that demonstrates how server-side sessions connect authentication to authorization. Django verifies the user's credentials at sign-in, then uses the server-side session to identify the user and enforce permissions on protected requests.

The task manager is deliberately small so the team can specify, implement, and verify the security behavior before the Part 2 handoff.

## Scope and success

- Anonymous visitors can sign in using seeded accounts. Signed-in users can list, view, create, rename, complete, reopen, and delete their own tasks.
- Administrators can also view a read-only account directory. Their role does not grant access to other users' tasks.
- A reviewer can start the app from the README on Windows, macOS (including Apple Silicon), or Linux, and use the seeded `user1`, `user2`, and `admin` accounts.
- The team can demonstrate the full task workflow and provide acceptance evidence for the feature, operational, and security requirements.

**Out of scope:** Public registration, password reset, task sharing, account administration, public deployment, and Part 2 activities.

## Agent handoff

Start here for scope, then read [SPEC.md](./SPEC.md) for required behavior and acceptance criteria and [PLAN.md](./PLAN.md) for implementation order and dependencies. The spec governs behavior; the plan can change without changing the requirements. Keep the requirement IDs stable and use them when reporting test evidence. If a proposed change affects a security requirement or expands scope, flag it for team approval rather than silently changing the contract.
