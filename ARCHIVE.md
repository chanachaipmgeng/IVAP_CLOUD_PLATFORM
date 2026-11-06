# archive/legacy-2026 — frozen archive branch

**Do not develop on this branch.** It exists only to preserve directories that were
removed from the active branches (`DEV` / `main`) on 2026-11-07 (PR `chore/archive-legacy`).

This branch points at the last state of `DEV` (commit `31b0bfa3`, after the
2026-11-07 history rewrite) plus this file. Nothing else was changed.

## What is preserved here

| Path | What it is | Last meaningful change |
|------|------------|------------------------|
| `legacy/ivap-project/` | The original IVAP_PROJECT monorepo (pre-rewrite): phase summaries, PPE detection reports, training notes, old docker-compose variants, scripts, docs. Imported in `93de5a3` "Archive the old IVAP_PROJECT files that had no remote". | 2026-11-07 |
| `legacy/ivap-ai-service/` | The original standalone AI inference service (Dockerfile, `src/`, `tests/`) that predated `backend/worker/`. | 2026-11-07 |
| `cityguard/` | A 3-file static demo (`index.html`, `app.js`, `style.css`) for a "CityGuard" landing/dashboard mock-up, unrelated to the current Angular frontend. | 2026-08-09 |

Everything else on this branch (`backend/`, `frontend/`, `docs/`, compose files, …)
is identical to `DEV` at that moment and is **not** the place to look for current code —
use `main` (release) or `DEV` (integration) instead.

## How to use

```bash
# browse without checking out
git show archive/legacy-2026:legacy/ivap-project/README.md
git ls-tree -r --name-only archive/legacy-2026 legacy/ cityguard/

# bring a single file back onto a working branch
git checkout archive/legacy-2026 -- legacy/ivap-project/scripts/<file>

# export the archived folders as a tarball
git archive --format=tar.gz -o legacy-2026.tar.gz archive/legacy-2026 legacy cityguard
```

Note: the pre-rewrite history (including the old SHAs) is kept offline in
`D:\Backup\AI_VISION_rescue_2026-11-07\git\pre-purge-mirror.bundle` — it is not on GitHub.
