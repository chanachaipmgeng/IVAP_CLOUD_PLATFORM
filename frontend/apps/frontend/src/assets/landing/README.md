# Landing page screenshots

PNG files served at `/assets/landing/*` on the public landing page (features, gallery, ML workflow).

**Source of truth:** `docs/product-hub/screenshots/` (Playwright capture).

## Refresh after Product Hub capture

```powershell
# 1. Capture latest UI (requires frontend + API — prefer nx serve for current routes)
.\scripts\capture-product-hub-screenshots.ps1 -BaseUrl "http://127.0.0.1:4250"

# 2. Copy into landing assets
.\scripts\sync-landing-screenshots.ps1
```

Mapping is defined in `scripts/sync-landing-screenshots.ps1` · paths in `landing.models.ts` (`imageUrl`).

| Landing file | Product Hub capture |
|--------------|---------------------|
| `command-center.png` | `command-center.png` (Map workspace) |
| `live-wall.png` | `live-wall.png` (Wall workspace `/command-center/wall`) |
| `live-stream.png` | `live-stream.png` |
| `face-monitor.png` | `face-monitor.png` |
| `dashboard.png` | `dashboard.png` |
| `analytics.png` | `analytics.png` |
| `events.png` | `events.png` |
| `pipelines.png` | `pipelines.png` |
| `cameras-list.png` | `cameras-list.png` |
| `users.png` | `users.png` |
| `playback.png` | `playback.png` |
| `settings-integration.png` | `settings-integration.png` |
| `ai-studio.png` / `ai-studio-training.png` | `ai-studio-training.png` |
| `ai-studio-datasets.png` | `ai-studio-datasets.png` |
| `ai-studio-playground.png` | `ai-studio-playground.png` |
| `ai-models.png` | `ai-models.png` |
| `superadmin-companies.png` | `superadmin-companies.png` |
| `landing.png` | `landing.png` (OG / meta — copy manually if needed) |

Recommended: dark theme captures (matches landing). Content-only `#main-content` shots from the capture script fit the landing frames.
