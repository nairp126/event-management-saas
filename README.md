# Event Management SaaS

A platform for creating events, registering attendees and checking them in by QR code.

**Status: closed, unfinished.** Last developed in January 2026. No further work is planned.

## What is here

- **Backend:** FastAPI with endpoints for events, attendees, tickets, attendance, reports, users and organizations
- **Frontend:** React, with pages for sign-in, events, attendees, tickets, QR scanning, reports and public registration
- **Infrastructure:** AWS CDK code, using Cognito for sign-in
- **Local services:** PostgreSQL and Redis through `docker-compose.yml`

## State as of December 2026

- The frontend type-checks and builds.
- The two backend tests collected (health checks) pass with `fastapi<0.110` and `httpx<0.28`. Newer versions fail.
- The full application was not run end to end.

## Known gaps

- **Attendance:** record updates, analytics and live updates are not implemented.
- **Tickets:** email delivery, bulk sending, export and event statistics are not implemented.
- **Reports:** listing, deletion, scheduling and emailing are not implemented.
- **Tests:** registration, ticketing and check-in have no passing test coverage.

## Running it

Untested as written. Copy `.env.template` to `.env` and fill in the values.

```bash
docker-compose up -d
cd backend && pip install -r requirements.txt "fastapi<0.110" "httpx<0.28"
cd ../frontend && npm ci && npm start
```

In a second terminal, start the backend with `uvicorn app.main:app --reload` from `backend/`. Sign-in needs an AWS Cognito user pool.

## License

[MIT + NO CLAUDE (MITNC-1.0)](LICENSE). It excludes Anthropic, PBC, so it is not an OSI-approved open source license.
