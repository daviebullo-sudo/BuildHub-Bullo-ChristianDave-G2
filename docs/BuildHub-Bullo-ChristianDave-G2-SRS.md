# BuildHub

**Final Software Requirements Specification**

- Student: Christian Dave M. Bullo
- Section: G2
- GitHub Repository: https://github.com/daviebullo-sudo/BuildHub-Bullo-ChristianDave-G2
- Deployment Link: https://buildhub-bullo-0uts.onrender.com
- Submission Date: December 8, 2026

## 1. Introduction

BuildHub is a Django web system for homeowners and small contractors to manage renovation projects. The implemented system includes account management, role-based dashboards, project tracking, budgets and expenses, materials, workers, tasks, progress, and profile management.

## 2. Users and Roles

### Homeowner

- Register and log in.
- Create, view, edit, and delete owned renovation projects.
- Record and delete expenses.
- Track materials and project tasks.
- Assign contractors and workers to supported project workflows.

### Contractor

- Register and log in.
- View assigned projects.
- View budgets and expenses.
- Track materials and progress.
- Manage workers and project tasks within assigned projects.

## 3. Implemented Features

1. Registration, login, logout, password reset, and role-based access.
2. Homeowner and contractor dashboards.
3. Profile view and editing.
4. Project creation, editing, detail, deletion, and status tracking.
5. Project expense recording and budget totals.
6. Material planning and purchase status tracking.
7. Worker assignment and task/milestone tracking.
8. Custom 404 page.
9. CSRF, authorization, input validation, and security hardening.

## 4. External Interfaces

The application uses Django server-rendered HTML templates, PostgreSQL through Supabase, WhiteNoise static-file storage, and Gunicorn as the production WSGI server.

## 5. Non-Functional Requirements

- Passwords are stored with Django's secure password hashing.
- Authorization checks prevent cross-role and cross-project access.
- The production deployment uses HTTPS, secure cookies, and `DEBUG=False`.
- Static assets are collected during deployment.
- Database migrations are applied during deployment.
- The PostgreSQL database is hosted online and is not SQLite.
- Invalid URLs display the project 404 template.

## 6. Deployment

The deployment configuration uses Render, Supabase, PostgreSQL, WhiteNoise, and Gunicorn. Hosting environment variables contain the Django secret key and Supabase database credentials. The Render build installs dependencies, runs `collectstatic`, and applies migrations.

## 7. Test Accounts

| Role | Username |
| --- | --- |
| Homeowner | demo_homeowner |
| Contractor | demo_contractor |

Demo account passwords are shared separately and are intentionally excluded from this repository.

The demo accounts share a sample in-progress kitchen renovation project with expenses, materials, a worker, and a project task.

## 8. Acceptance Testing

The following flows are acceptance-tested:

- Public HTTP 404 and role-specific login behavior.
- Homeowner registration and project management.
- Contractor assignment and read-only project access.
- Expense, material, worker, and task operations.
- Unauthorized access and cross-owner protection.
- Static asset loading in production.
