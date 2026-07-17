# Landing page screenshots

PNG files served at `/assets/landing/*` on the public landing page (features, gallery, ML workflow).

**Source of truth:** `docs/product-hub/screenshots/` (Playwright capture).

## Refresh after Product Hub capture

```powershell
# 1. Capture latest UI (requires frontend + API)
.\scripts\capture-product-hub-screenshots.ps1

# 2. Copy into landing assets
.\scripts\sync-landing-screenshots.ps1
```

Mapping is defined in `scripts/sync-landing-screenshots.ps1` · paths in `landing.models.ts` (`imageUrl`).

| Landing file | Product Hub capture |
|--------------|---------------------|
| `live-stream.png` | `live-stream.png` |
| `face-monitor.png` | `face-monitor.png` |
| `dashboard.png` | `dashboard.png` |
| `analytics.png` | `analytics.png` |
| `ai-studio.png` | `ai-studio-training.png` |
| `ai-models.png` | `ai-models.png` |
| `events.png` | `events.png` |
| `pipelines.png` | `pipelines.png` |
| `superadmin-companies.png` | `superadmin-companies.png` |
| `ai-studio-datasets.png` | `ai-studio-datasets.png` |
| `ai-studio-playground.png` | `ai-studio-playground.png` |
| `live-wall.png` | `live-wall.png` (spare / future use) |

Recommended: dark theme captures (matches landing). Content-only `#main-content` shots from the capture script fit the landing frames.
