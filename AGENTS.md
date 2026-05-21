# AGENTS.md

## Agent Skills (auto-load)

Project skills live under `.cursor/skills/`. **Read matching `SKILL.md` files at task start** — the user does not need to type `/skill-name`. Routing table: `.cursor/rules/agent-skills.mdc` (always applied).

| Skill | Path |
|-------|------|
| Full-stack (API + worker + Angular) | `.cursor/skills/ivap-full-stack/SKILL.md` |
| Enterprise conventions (flags, adapters, migrations) | `.cursor/skills/enterprise-platform/SKILL.md` |
| GPU training failures / resume | `.cursor/skills/ai-studio-gpu-training/SKILL.md` |

## Cursor Cloud specific instructions

### Services overview

| Service | How to run | Port |
|---------|-----------|------|
| PostgreSQL + pgvector | `sudo docker start postgres` (container already created) | 5432 |
| Redis 7 | `sudo docker start redis` (container already created) | 6379 |
| Backend API (FastAPI) | `cd backend && source .venv/bin/activate && uvicorn app.main:app --reload --host 0.0.0.0 --port 8000` | 8000 |
| Frontend (Angular 21) | `cd frontend && npx ng serve --host 0.0.0.0 --port 4200` | 4200 |

### Running services (startup caveats)

- **Docker daemon must be running** before starting PostgreSQL/Redis containers: `sudo dockerd &>/tmp/dockerd.log &` then wait ~3s.
- The backend requires `/app/snapshots`, `/app/clips`, and `/app/playground` directories to exist (auto-created from Docker, but in local dev must be created manually): `sudo mkdir -p /app/snapshots /app/clips /app/playground && sudo chown -R ubuntu:ubuntu /app`.
- The backend `.env` file is at `backend/.env` (copy from `backend/.env.example` if missing). The defaults point to `localhost` which works when Docker containers expose ports.
- **Database migrations**: `cd backend && source .venv/bin/activate && alembic upgrade head`
- **Seed data** (creates test users/companies/cameras): `python -m scripts.seed_mockup && python -m scripts.seed_algorithms`

### Login credentials (mockup data)

| Role | Email | Password |
|------|-------|----------|
| Superadmin | admin@ivap.io | password123 |
| Company Admin | admin@acmemfg.com | password123 |
| Company Admin | admin@visionsec.com | password123 |
| User | user1@acmemfg.com | password123 |

### Testing

- Backend tests: `cd backend && source .venv/bin/activate && pytest -v` (uses SQLite in-memory, no external deps needed)
- Frontend build check: `cd frontend && npx ng build`
- 5 camera-related tests have pre-existing failures (use `rtsp_url` instead of `stream_url` field).

### Non-obvious gotchas

- The AI worker and training worker require GPU/CUDA and are not needed for API+UI development. They are optional services.
- `passlib[bcrypt]` requires `bcrypt>=4.0.1,<4.1.0` specifically (pinned in requirements.txt). Do not upgrade bcrypt.
- The frontend uses `npm` (not pnpm/yarn) — confirmed by `package-lock.json` and `packageManager` field.
- Angular 21 uses Zoneless + Signals — all components are standalone with lazy-loaded routes.
- TailwindCSS v4 is configured via `.postcssrc.json` (PostCSS plugin), not a `tailwind.config.js` file.
- The frontend dev server (Vite-based via `@angular/build`) serves on port 4200 but does NOT proxy `/api/*` to the backend automatically in dev mode — when testing the full UI flow, both backend (:8000) and frontend (:4200) must run, and the frontend `environment.ts` uses `http://localhost:8000` as the API base URL.
