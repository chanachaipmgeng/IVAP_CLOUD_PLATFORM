# Responsive layout & PWA

Phase 3 UI modernization — breakpoints, mobile Command Center / Wall / ROI modes, and the optional Progressive Web App.

**Depends on:** `feat/design-system-a11y` for `@ivap/ui` primitives (this branch builds on `origin/DEV` and does **not** duplicate that library).

## Breakpoint audit (key routes)

| Width | Role | Shell / nav | List pages | Heavy canvases |
|------:|------|-------------|------------|----------------|
| **360** | Phone portrait | Header densified (≤375); lang/theme in overflow menu; drawer sidenav | Pipelines/cameras default **grid** if no `*_view_mode`; tables H-scroll inside `.ivap-panel` | CC alerts-first; Wall 1×1 + events first; ROI **read-only** |
| **768** | Tablet | Drawer → persistent sidebar at `md` (768) | Filter/page toolbars stack ≤767.98 | Compact CC/Wall modes end |
| **1024** | Laptop | Section rails vertical; page content `overflow-x: clip` ≤1023 | Dual toolbars side-by-side | Full CC 3-col / Wall layouts |
| **1440** | Desktop NOC | Full chrome | Table defaults | Map + multi-slot wall |

Shared CSS: `frontend/apps/frontend/src/app/shared/styles/mobile-layout.scss` (imported from `styles.scss`).

Layout utilities / padding rules remain in `docs/frontend-ui-chrome.md` (H11–H14) — do **not** re-pad `#main-content` children.

### Mobile “alerts-first / read-only”

| Surface | Behavior ≤767.98px |
|---------|--------------------|
| **Command Center map** | Alert list + status first; Leaflet/floor-plan collapsed until “Show map”; place-camera disabled; live wall thumbs hidden |
| **Video Wall** | Events aside ordered first; layout forced to **1×1** |
| **ROI editor** | Preview only — pointer drawing disabled with banner |

## PWA (feature-flagged)

| Piece | Location / flag |
|-------|-----------------|
| Web app manifest | `apps/frontend/public/manifest.webmanifest` + icons under `public/icons/` |
| Angular service worker | `apps/frontend/ngsw-config.json`; production build sets `serviceWorker` in `project.json` |
| Runtime gate | `ENABLE_PWA=1` → `GET /system/features` field `pwa` → `PwaService.bootstrap()` registers `ngsw-worker.js` |
| Offline shell | Prefetch app shell (index + JS/CSS) + freshness cache for `/api/v1/system/features`; navigation fallback to `index.html` (login + dashboard routes work offline once visited) |
| Web Push stub | `ENABLE_WEB_PUSH=1` + `VAPID_PUBLIC_KEY=<public>` → Settings → Notifications “Browser push”; `PwaService.enableWebPush()` / `SwPush` |
| HTTPS | Required for install + push — use `docker-compose.https.yml` / `scripts/setup-https-cert.ps1` on LAN |

### Env vars

```bash
ENABLE_PWA=0              # default off — register SW + installable manifest behavior
ENABLE_WEB_PUSH=0         # default off — show push permission UI
VAPID_PUBLIC_KEY=         # browser applicationServerKey only (never commit the private key)
# VAPID_PRIVATE_KEY=      # server-side signing — not wired yet; document for ops when enabling broadcast
```

Push payload shape expected by Angular ngsw (when a future broadcaster is added):

```json
{
  "notification": {
    "title": "Critical event",
    "body": "PPE violation — Line A",
    "data": { "url": "/app/events" }
  }
}
```

Subscription persistence / VAPID signing API is intentionally **stubbed** — wire a `POST /notifications/web-push/subscribe` later.

## Usability note

Onboarding / empty / error states were already improved elsewhere. This slice **skips** further notification-center polish and saved-views entry points (higher risk / overlap with list UX) — leave those for a follow-up.

## Validation

```bash
cd frontend
npm run i18n:check
npx nx lint frontend
npx nx test frontend --watch=false
npx nx build frontend --configuration=production
```
