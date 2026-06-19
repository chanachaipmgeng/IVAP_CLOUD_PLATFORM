# Landing feature screenshots

The landing page (`landing-features.component`) shows a product screenshot for each
feature tab. Drop the files below here and they appear automatically — when a file
is missing the UI falls back to a styled mock placeholder (no broken image).

| File | Feature tab | Source screen |
|------|-------------|---------------|
| `live-stream.webp` | Live & Video Wall | `/app/live` (or video wall) |
| `face-monitor.webp` | จดจำใบหน้า | `/app/face-monitor` |
| `dashboard.webp` | แดชบอร์ด SOC | `/app/dashboard` |
| `analytics.webp` | Spatial Analytics | `/app/analytics` |
| `ai-studio.webp` | AI Studio | `/app/ai-studio` |
| `ai-models.webp` | Algorithms & AI Models | `/app/ai-models` |

Paths are defined in `src/app/features/landing/landing.models.ts` (`imageUrl`).

## Recommended specs
- **Format:** WebP (quality ~80) for small size.
- **Aspect ratio:** 16:10 (the mock frame is `aspect-video`-ish). ~1280×800 looks crisp on retina.
- **Theme:** capture in **dark mode** to match the landing page.
- **Content:** real product UI with representative (non-sensitive) demo data.

## How to capture
Use the running app and grab each screen, or adapt the existing helper:
`scripts/capture-product-hub-screenshots.ps1`. Then sync into this folder:

```powershell
.\scripts\sync-landing-screenshots.ps1
```

See `src/assets/landing/README.md` for the full filename mapping.
