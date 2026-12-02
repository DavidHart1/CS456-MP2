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

### 4. Configure the Django secret key

Linux or macOS:

```bash
export DJANGO_SECRET_KEY="$(python -c 'from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())')"
```

Windows PowerShell:

```powershell
$env:DJANGO_SECRET_KEY = python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Keep the secret key private. Configure it in each new
terminal session and retain the same key when existing
sessions need to remain valid.

### 5. Apply database migrations

```bash
python manage.py migrate
```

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

These tests are intentionally red until `/login/` and `seed_demo` are
implemented. The proposed one-time initialization design is recorded in
[ADR 0001](./docs/adr/0001-one-time-demo-initialization.md).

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

## Verification Results

- Django system check: Passed
- Database migrations: Passed
- STM-02 foundation tests: 5 passed, 0 failed
- Linux development environment: Verified
- Windows: Pending verification
- Apple Silicon macOS: Pending verification

## Project Status

STM-02 foundation implemented.
Authentication, session management, task management,
Docker Compose, and HTTPS configuration will be
implemented in subsequent tasks.
