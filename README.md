# Resume Intelligence System

AI-powered resume repository & smart filtration (MVP). See `MVP.md` (scope), `V2.md` (roadmap), and `MVP_BUILD_PLAN.md` (execution plan).

## Quick start

```bash
cp .env.example .env      # then add your OPENAI_API_KEY
docker compose up --build
# in a second terminal:
make seed                 # create demo users + sample resumes
```

- Backend API: http://localhost:8000 (docs at `/docs`)
- Frontend: http://localhost:3000

Demo users (after `make seed`):
- Admin: `admin@example.com` / `admin123`
- Recruiter: `recruiter@example.com` / `recruiter123`

## Layout

- `backend/` — FastAPI app (services, models, schemas, workers)
- `frontend/` — Next.js app (App Router + Tailwind + shadcn/ui)
- `data/` — uploaded resume files (gitignored)

## Commands

| Command | What it does |
|---|---|
| `make up` | Build + run all services |
| `make seed` | Seed demo users + synthetic resumes |
| `make test` | Run backend tests |
| `make migrate` | Run Alembic migrations |
| `make logs` | Tail backend + frontend logs |
