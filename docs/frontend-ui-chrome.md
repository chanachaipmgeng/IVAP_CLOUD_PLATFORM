# Frontend UI chrome (M3 app shell + IVAP tokens)

Tenant/superadmin app uses **Material 3** as the default for Angular components inside **`.ivap-app-shell`** (opaque surfaces, stock M3 typography). **Landing** and **auth** marketing shells use **`ivap-m3-native`** + M3 panels; **`brand-mark`** keeps gradient logo tiles. Theme switch: `ThemeService` → `document.documentElement.dataset.theme` + classes `ivap-theme-dark` / `ivap-theme-light` (`dark` default, `light` via `data-theme='light'`).

## Material 3 + IVAP tokens

Angular Material **21 (MDC / M3)** is themed via [`frontend/src/app/core/theme/material-theme.scss`](frontend/src/app/core/theme/material-theme.scss):

| Layer | Role |
|-------|------|
| **`mat.define-theme()`** | Separate **dark** / **light** maps (cyan M3 palette + CSS teal primary via token bridge, violet tertiary, Inter typography, density `0`) applied on `html:not([data-theme='light'])` and `html[data-theme='light']` |
| **IVAP semantic vars** | `--bg-*`, `--glass-*`, `--accent-*` in `styles.scss` — flip when `ThemeService` toggles |
| **Token bridge** | `@mixin ivap-material-token-bridge` maps IVAP vars → **`--mat-sys-*`** and form-field tokens (`--mat-form-field-outlined-*`) so M3 components follow the same brand |
| **Glass overrides** | In-app Material uses opaque **`--mat-sys-surface-container*`** via **`.ivap-app-shell`**; floating overlays use **`--ivap-mat-overlay-surface`** |

**Rules for new UI:**

- Prefer **`var(--mat-sys-*)`** / **`var(--mat-form-field-outlined-*)`** in shared SCSS — not hard-coded hex or per-page `.mat-mdc-*` overrides.
- **Focus tokens:** `--ring-focus` lives in `app/core/theme/tokens.scss`; Material form-field inputs are excluded from the global ring (see § Form fields → Focus ring).
- Inside **`.ivap-app-shell`**: **`mat-flat-button color="primary"`** / **`mat-stroked-button`**; dialogs → **`APP_M3_DIALOG_DEFAULTS`**; MatSnackBar → **`{ ...APP_M3_SNACKBAR_DEFAULTS, … }`**; toasts → **`APP_M3_TOASTR_DEFAULTS`** in **`provideToastr`** (`app.config.ts`).
- Do **not** add feature-level Material skin overrides — extend `material-theme.scss`, `styles.scss` (`.ivap-app-shell` block), or `ivap-m3-native-zone` if a new surface type needs reset.
- **`mat-table`** headers inside **`.ivap-app-shell`** use stock M3 typography (not legacy uppercase 11px).

## App shell + M3 zone (`.ivap-app-shell` / `.ivap-m3-native`)

**Default tenant/superadmin chrome** — not a gradual pilot anymore.

| Piece | Location |
|-------|----------|
| App shell root | **`ivap-app-shell`** on `tenant-layout` / `superadmin-layout` root `<div>` — M3 **`mat-mdc-card` / `mat-mdc-table`** defaults |
| Zone mixin | `@mixin ivap-m3-native-zone` in `material-theme.scss` |
| Global class | `.ivap-m3-native { @include ivap-m3-native-zone(); }` on `<main>`, sidebar, feature hosts |
| Dialog | **`APP_M3_DIALOG_DEFAULTS`** (`APP_DIALOG_DEFAULTS` is an alias); `panelClass: 'app-m3-dialog-pane'`; `app-standard-dialog-pane` = same CSS |

**Inside the zone:** `.ivap-panel` / `.glass-inset-row` / `.mat-mdc-card` / `.mat-mdc-table` use `--mat-sys-surface-container*` (no blur, no neon border); table headers revert to normal M3 typography; outlined fields use transparent fill.

## M3 component standards (tenant / superadmin)

Single standard for Angular Material inside **`.ivap-app-shell`** (root on tenant/superadmin layout):

| Material component | Standard |
|---|---|
| Primary action | `mat-flat-button color="primary"` |
| Secondary / cancel | `mat-stroked-button` |
| Destructive confirm | `mat-flat-button color="warn"` |
| Icon action | `mat-icon-button` |
| Form field (page) | `mat-form-field ivapField="form"` |
| Form field (toolbar) | `mat-form-field ivapField="toolbar"` in **`.ivap-filter-toolbar`** |
| Dialog | `{ ...APP_M3_DIALOG_DEFAULTS, data }` |
| Select / menu / autocomplete / datepicker | Opaque **`--ivap-mat-overlay-surface`** (token bridge) |
| Media frame / Event Card | **`.ivap-panel`** + hover (`hover:-translate-y-1 hover:shadow-lg`) + **`.m3-chrome-bar`** (window dots) |
| Table | `mat-table` in **`.ivap-panel`**; M3 header typography |
| Card | `--mat-sys-surface-container` + `--mat-sys-outline-variant` |
| Filter toggles | **`ivap-toggle-group`** — opaque track, no blur |
| Paginator | **`app-ivap-paginator`** — M3 shell tokens |
| SnackBar | `{ ...APP_M3_SNACKBAR_DEFAULTS, duration: … }` — constant in `app-dialog-defaults.ts` |
| Toastr | **`APP_M3_TOASTR_DEFAULTS`** in `provideToastr`; detection events → **`EVENT_DETECTION_TOAST_CONFIG`** (`m3-toast--event`) |

**Dialog components (required):** Every `MatDialog` content component must set **`host: { class: 'ivap-m3-native block' }`** — dialogs render on `document.body`, outside layout `<main>`. Open with **`{ ...APP_M3_DIALOG_DEFAULTS, data }`**. Cancel/Close → **`mat-stroked-button`** (never bare **`mat-button`**).

**Borders & media (app shell):** Do **not** use **`cyber-border`** / **`neon-border`** on tenant/superadmin pages — use **`border`** + **`border-color: var(--mat-sys-outline-variant)`** (or semantic `--border-color` on tinted banners). Video/stream shells: **`app-media-player`** default `shellClass` includes `border`; pass the same pattern in `[shellClass]` overrides (Live, Face monitor, events).

**Action buttons:** Primary/CTA → **`mat-flat-button color="primary"`** only — no inline **`linear-gradient`** on app-shell buttons. Decorative avatar **`brand-mark`** / list initials may keep gradient circles.

**Out of scope (decorative only):** **`brand-mark`** gradient logo tiles on landing/auth header — not structural chrome.

## Hybrid brand motion (`html.ivap-brand-motion`)

**Two layers (Scope B):** (1) **M3 structure** — `--mat-sys-*` surfaces, Material buttons, `.ivap-panel`; (2) **IVAP motion** — glow, scan lines, aurora orbs, pulse (decorative; never on primary buttons).

| Piece | Location |
|-------|----------|
| Bootstrap | `app.ts` → `document.documentElement.classList.add('ivap-brand-motion')` |
| Global styles | [`shared/styles/brand-motion.scss`](frontend/src/app/shared/styles/brand-motion.scss) (imported in `styles.scss`) |
| Aurora | `app-aurora-backdrop tone="m3"` on tenant/superadmin/landing + `:host-context(html.ivap-brand-motion)` in `aurora-backdrop.component.scss` (orbs + grid) |
| Auth hero | `auth-feature-panel` **`ivap-m3-native`** + `auth-shell.scss` — scan/orbs/ring pulse under `:host.ivap-m3-native:host-context(html.ivap-brand-motion)` |
| Landing | `landing-page ivap-m3-native` — scan line, panel accent, mock-frame glow (overrides in `brand-motion.scss`) |
| KPI | `app-statistics-card` — M3 surface + **`--kpi-glow`** hover when brand-motion active |
| Toasts | **`m3-toast`** surface + type-colored glow on hover; **`m3-toast--event`** icon pulse |

**Accessibility:** `brand-motion.scss` respects **`prefers-reduced-motion: reduce`** (dampens orbs, hides landing scan, stops toast icon pulse).

**Do not:** reintroduce **`cyber-border`** / **`glass-panel` blur** on app-shell sections; do not add new **`btn-cyber-*`** usages (legacy in `tailwind.css` only).

### App chrome constants (`app-dialog-defaults.ts`)

| Constant | Use |
|----------|-----|
| **`APP_M3_DIALOG_DEFAULTS`** | `MatDialog.open(…, { …APP_M3_DIALOG_DEFAULTS, data })` — alias **`APP_DIALOG_DEFAULTS`** |
| **`APP_M3_SNACKBAR_DEFAULTS`** | `snackBar.open(msg, action, { …APP_M3_SNACKBAR_DEFAULTS, duration })` |
| **`APP_M3_TOASTR_DEFAULTS`** | `provideToastr({ …APP_M3_TOASTR_DEFAULTS, … })`; per-call override e.g. playback **`toast-mini`** |

## M3 design tokens (elevation · shape · spacing · typography · motion · icons)

Canonical source: [`frontend/src/app/core/theme/tokens.scss`](frontend/src/app/core/theme/tokens.scss) (`--ivap-m3-*`). Applied globally in **`.ivap-app-shell`** + **`ivap-m3-native-zone`** (`material-theme.scss`, `styles.scss`). Prefer tokens over hard-coded `px` / `rem` in feature SCSS.

### Shape (corner radius)

| Token | Value | Use |
|-------|-------|-----|
| `--ivap-m3-shape-xs` | 4px | Chips, dense controls |
| `--ivap-m3-shape-sm` | 6px | Inset rows, kbd, small pills |
| `--ivap-m3-shape-md` | 8px | **`.ivap-panel`**, cards, nav links, snackbar |
| `--ivap-m3-shape-lg` | 12px | Dialogs, auth form card |
| `--ivap-m3-shape-xl` | 16px | Hero / marketing only |
| `--ivap-m3-shape-full` | 999px | Language pill, badges |

Bridged to **`--mat-sys-corner-*`** in `ivap-material-token-bridge`.

### Elevation (shadow)

App shell surfaces stay **flat** (`--ivap-m3-elevation-0`) — border + surface tint, not glass blur.

| Token | Use |
|-------|-----|
| `--ivap-m3-elevation-0` | Panels, cards, tables (default) |
| `--ivap-m3-elevation-1` | Subtle hover (section rail, lang pill) |
| `--ivap-m3-elevation-2` | Popovers / menus (`--shadow-popover`) |
| `--ivap-m3-elevation-3` | Dialog + **`m3-snackbar`** |
| `--ivap-m3-elevation-4` | Side drawer (`--shadow-elevated`) |
| `--ivap-m3-elevation-hover-ring` + `--ivap-m3-elevation-hover-lift` | Interactive card hover (pipeline tiles, `.mat-mdc-card`) |

### Spacing

4px base scale (`--space-1` … `--space-10`). App shell layout aliases:

| Token | Maps to | Use |
|-------|---------|-----|
| `--ivap-m3-space-page-inline` | 24px | Page shell horizontal rhythm |
| `--ivap-m3-space-page-block` | 16px | Section vertical gap |
| `--ivap-m3-space-panel` | 20px | Panel / dialog padding |
| `--ivap-m3-space-section` | 24px | Between major blocks |
| `--ivap-m3-space-toolbar-gap` | 8px | Filter / page toolbar gaps |
| `--ivap-m3-toolbar-height` | 40px | **`.ivap-filter-toolbar`**, **`.ivap-page-toolbar`** |

### Typography (Inter — M3 roles)

| Role | Token size | Weight | Tracking | Use |
|------|------------|--------|----------|-----|
| Display | `--ivap-m3-type-display-size` (28px) | 600 | -0.01em | **`.page-title`**, hub headers |
| Headline | 22px | 600 | 0 | Section headers (`h2`) |
| Title | 18px | 600 | 0 | Dialog titles |
| Body | 14px | 400 | 0.1px | Default app text, table cells |
| Label | 12px | 500 | 0.04em | Section rail titles, filter labels |
| Table header | 14px | 500 | 0.1px | **`mat-table`** headers (not uppercase) |

Section subtitles → **`--mat-sys-on-surface-variant`** at body size.

### Motion

| Token | Value | Use |
|-------|-------|-----|
| `--ivap-m3-motion-easing-standard` | `cubic-bezier(0.2, 0, 0, 1)` | Default transitions |
| `--ivap-m3-motion-duration-short4` | 200ms | Hover border/shadow |
| `--ivap-m3-motion-duration-medium1` | 250ms | Legacy `--duration-normal` |
| `@mixin ivap-m3-transition(...)` | `material-theme.scss` | Shared SCSS transitions |

Respects **`prefers-reduced-motion`** globally (`tokens.scss`).

### Icons (`mat-icon`)

| Token | Size | Use |
|-------|------|-----|
| `--ivap-m3-icon-sm` | 18px | Toolbar inline icons (filter/page toolbar) |
| `--ivap-m3-icon-md` | 24px | Default, **`mat-icon-button`**, sidebar nav |
| `--ivap-m3-icon-inline` | 20px | Optional dense inline |

Fixed square tiles (KPI, empty state, brand): **`icon-tile`** / **`brand-mark`** in `tailwind.css` — do not resize with raw `!text-*` only.

**List avatars & hub accent tiles:** **`ivap-avatar-initial`** (+ optional **`--tertiary`**) for table row initials; **`ivap-icon-tile-accent`** (+ **`--tertiary`**) for hub card icons — use **`--mat-sys-*-container`** tokens, not inline gradient ( **`brand-mark`** logo gradient is unchanged).

**App shell:** `.ivap-app-shell` + **`ivap-m3-native`** on `<main>` + feature hosts extends **`ivap-m3-native-zone`** (panels, KPI hover, section rails).

**Migrated pages (Settings):** `SettingsSecurityComponent`, `SettingsNotificationsComponent`, `SettingsAiComponent`, `SettingsApiKeysComponent`, `SettingsEnterpriseComponent`, `SettingsDataExportsComponent`, `SettingsDeliveryLogsComponent`, `SettingsWorkerComponent`, `SettingsIntegrationComponent` — `host: { class: 'ivap-m3-native block' }`; **`mat-flat-button color="primary"`** / **`mat-stroked-button`**; forms **`ivapField="form"`** (toolbar: **`ivapField="toolbar"`**); dialogs → **`APP_M3_DIALOG_DEFAULTS`**. **`app-worker-model-reload-panel`** — M3 table borders only (parent **`ivap-panel`** shell).

**Migrated pages (Superadmin Operations):** `AuditLogsComponent`, `SystemLogsComponent`, `CompanyManagementComponent`, `PlatformUsersComponent`, `GlobalModelsComponent`, **`ObservabilityComponent`**, **`FeatureFlagsComponent`** — same host/button/table patterns; filter rows use **`.ivap-filter-toolbar`** + **`ivapField="toolbar"`** where applicable; dialogs → **`APP_M3_DIALOG_DEFAULTS`** with **`ivap-m3-native`** host on **`CompanyDialogComponent`**, **`CompanyUsageDialogComponent`**, **`UserDialogComponent`**, **`FaceEnrollDialogComponent`**, **`AIModelDialogComponent`**, **`RbacRoleDialogComponent`**, **`ApiKeyCreatedDialogComponent`**, **`PlaybackShortcutsDialogComponent`**, and all AI Studio dataset/training dialogs. Observability uses **`app-worker-model-reload-panel surface="m3"`** (Settings Worker uses the same).

**Migrated pages (Auth + Users):** `LoginComponent`, `RegisterComponent`, `ForgotPasswordComponent` — `host: { class: 'ivap-m3-native block' }` on form-side pages (left hero panel stays Cyber Glass); **`auth-form-card`** uses M3 surface via zone mixin; submit **`mat-flat-button color="primary"`**; **`app-auth-field`** → **`ivapField="form"`**. `UserManagementComponent` — same zone + **`APP_M3_DIALOG_DEFAULTS`**. **`UserDialogComponent`**, **`FaceEnrollDialogComponent`**, **`FaceEnrollmentComponent`** — dialog/page hosts **`ivap-m3-native`**; cancel **`mat-stroked-button`**; no gradient save buttons.

**Migrated pages (AI Models):** `CompanyAiModelsComponent` (`/app/ai-models`) — `ivap-m3-native` + filter toolbar + cards/table view; edit dialog → **`APP_M3_DIALOG_DEFAULTS`** + **`AIModelDialogComponent`** forms use **`ivapField="form"`**.

**Migrated pages (Pipelines):** `PipelineListComponent` (`/app/pipelines`) — `ivap-m3-native` + **`.ivap-page-stack`**; **KPI row** `app-kpi-grid` + clickable status cards (`ivap-kpi-filter-btn`); **`.ivap-filter-toolbar`** (search, location, ROI, schedule, saved views) + **`.ivap-page-toolbar`** (columns, export CSV/Excel, preset, view toggle); bulk bar **`ivap-bulk-action--*`**; table/grid + **`#sharedPipeMenu`** / `rowMenuContext`; **`PresetCameraSelectDialogComponent`**; primary **`mat-flat-button color="primary"`**; create/edit/confirm → **`APP_M3_DIALOG_DEFAULTS`** + **`PipelineDialogComponent`** (`ivap-m3-native`, stepper **`ivapField="form"`**, **`subscriptSizing="dynamic"`**); camera quick-edit opens **`CameraDialogComponent`** with M3 defaults.

**Migrated pages (Tenant hubs):** Hub layouts use M3 section rails; route sections use `ivap-m3-native` + **`APP_M3_DIALOG_DEFAULTS`**:

| Hub / area | Components |
|------------|------------|
| **Events** | `EventListComponent`, `EventDetailDialogComponent`, `EventDetailViewComponent`, delete/assign dialogs |
| **Cameras** | `CameraListComponent`, `CameraDialogComponent`, `CameraPreviewDialogComponent`, `CameraHealthComponent` |
| **Live / Command Center** | `CommandCenterComponent` (Map \| Wall shell), `CommandCenterMapComponent`, `LiveStreamComponent`, `VideoWallComponent` (CC `/wall`), `FaceMonitorComponent`, `PlaybackComponent` — stream shells use M3 **`border`** (no **`cyber-border`**) |
| **Locations** | `LocationListComponent`, `LocationDialogComponent`, `EmapLocationComponent` |
| **Dashboard / Analytics** | `DashboardComponent`, `AnalyticsComponent` |
| **Algorithms** | `AlgorithmStoreComponent`, `AlgorithmDetailDialogComponent` |
| **Profile / Company** | `ProfileComponent`, `CompanyProfilePanelComponent` |
| **AI Studio** | `PlaygroundComponent`, dataset list/detail + upload/create dialogs, training list/detail + create/delete dialogs, `DriftAlertsComponent` |

Inside migrated zones: no `btn-cyber-*`, no manual `dense-field` on forms (toolbar fields get `dense-field` via **`IvapFormFieldDirective`**); table headers use stock M3 typography.

**Shell (M3):** Root **`ivap-app-shell`**; `<aside class="ivap-m3-native app-sidebar …">` + `<main class="ivap-m3-native …">` — sidebar/top bar use **`--mat-sys-surface-container*`**; nav **`nav-sidebar-link`** + **`nav-active`**; footer **`mat-stroked-button`**. **Top bar:** **`.app-shell-header`** — breadcrumb/title tokens, **`.app-shell-cmd-trigger`**, **`.app-shell-kbd`**, online status chip (**`--mat-sys-surface-container`** border, not glass); **`app-language-switcher`** M3 pill. Brand **`brand-mark`** gradient kept.

**Shell overlays (M3):** **`CommandPaletteComponent`** + **`NotificationDrawerComponent`** — **`ivap-panel`** / M3 tokens (no **`neon-border`**). **Mat select / menu / autocomplete / datepicker** → opaque **`--ivap-mat-overlay-surface`**. **MatSnackBar** → **`m3-snackbar`**. Dashboard **recent event** tiles use **`--mat-sys-surface-container`** hover.

**Dashboard header (reference):** แยก **`ivap-filter-toolbar`** (ช่วงวัน, กรองกล้อง/pipeline, last-update chip) กับ **`ivap-page-toolbar`** (`mat-icon-button` รีเฟรช/แจ้งเตือน, status badges) — อย่าใส่ `mat-form-field` toolbar ปน `mat-stroked-button` icon-only โดยไม่มี wrapper มาตรฐาน

**Hub section rails (M3):** **`app-settings-nav`**, **`app-ai-studio-nav`**, **`app-live-nav`**, **`app-cameras-nav`**, **`app-superadmin-ops-nav`** — `<nav class="ivap-m3-native ivap-section-rail ivap-panel">`; link/active/hover via **`ivap-m3-native-zone`** (primary container active, no cyan border-left / mobile glow). Legacy cyber rules remain in **`section-rail.scss`** for non-M3 contexts only.

**Hub page headers (M3):** Hub layout roots **`ivap-m3-native ivap-section-page`** (Settings, AI Studio, Live, Cameras, Superadmin ops) — **`page-title`** uses subtle **M3 title gradient** (`primary` → `tertiary` via **`--mat-sys-*`**, not legacy **`page-title-gradient`** cyber class); **`page-subtitle`** → **`--mat-sys-on-surface-variant`**. Sub-section titles: **`app-settings-section-header`**, **`app-ai-studio-section-header`** use flat **`--mat-sys-on-surface`**. **List pages** (Dashboard, Events, Pipelines, Analytics) use **`page-header`** / **`page-header-title`** / **`page-header-actions`**.

**Shell overlays (M3):** **`CommandPaletteComponent`**, **`NotificationDrawerComponent`**, **`SideDrawerComponent`** — **`ivap-panel`** / M3 tokens. Overlays on `body`: select/menu/autocomplete/datepicker → **`--ivap-mat-overlay-surface`**; **MatSnackBar** → **`m3-snackbar`**.

**M3 accent polish (selective):** **`ivap-m3-native-zone`** — page title gradient; nav hover; **list/card tiles** (pipeline cards, alarm tiles, generic **`.mat-mdc-card`**, **`app-statistics-card`**) → M3 hover ring; with **`ivap-brand-motion`**, KPI tiles also get **`--kpi-glow`** accent hover.

**Shell ambience:** **`app-aurora-backdrop tone="m3"`** on tenant/superadmin/landing — subtle M3 wash by default; **`html.ivap-brand-motion`** restores floating orbs + cyan grid (see `brand-motion.scss` + `aurora-backdrop.component.scss`).

**Toasts (M3):** **`APP_M3_TOASTR_DEFAULTS`** in **`provideToastr`** (`app.config.ts`) — **`m3-toast`** / **`m3-toast-title`** / **`m3-toast-message`**. Live detection alerts add **`m3-toast--event`** via **`EVENT_DETECTION_TOAST_CONFIG`** + **`m3-toast-event-*`** HTML in **`event-toast-message.ts`**. MatSnackBar → **`APP_M3_SNACKBAR_DEFAULTS`**.

**Global shared (M3):** `ConfirmDialogComponent`, `SavedViewsBarComponent`, `EmptyStateComponent`, `DateRangeFilterComponent`, **`FilterBarComponent`**, error pages (404/403/500), `ErrorBoundaryComponent`, `WelcomeWizardComponent`, `JsonSchemaFormComponent`, **`SaveToDatasetDialogComponent`**, **`SavedViewNameDialogComponent`**; core guards/services → **`APP_M3_DIALOG_DEFAULTS`** (`UnsavedChangesGuard`, `SessionTimeoutService`, `EventDetailLauncherService`).

**Legacy utilities:** `btn-cyber-*` in `tailwind.css` — **do not use** in new UI (app shell uses Material buttons; landing/auth use `mat-flat-button` / `mat-stroked-button`).

### Checklist — new tenant UI

```
- [ ] Layout renders under `.ivap-app-shell` (tenant/superadmin) — Material defaults already M3
- [ ] Feature page: `host: { class: 'ivap-m3-native block' }` when panels/rails need zone mixin
- [ ] Dialog component: **required** `host: { class: 'ivap-m3-native block' }` + `{ ...APP_M3_DIALOG_DEFAULTS, data }`
- [ ] Primary → `mat-flat-button color="primary"`; secondary/cancel → `mat-stroked-button`; no `btn-cyber-*`; no inline gradient on actions
- [ ] Form fields: `ivapField="form"` or `toolbar` in `.ivap-filter-toolbar` (every `mat-form-field`); inner input/select **must not** get global `--ring-focus` (see § Form fields → Focus ring)
- [ ] Section shells: `.ivap-panel`; KPI row: `app-kpi-grid` + `app-statistics-card` (do not hand-roll mat-card KPIs)
- [ ] Borders: `border` + `--mat-sys-outline-variant` — no `cyber-border` / `neon-border` in app shell
- [ ] Snackbars → `{ ...APP_M3_SNACKBAR_DEFAULTS, duration: … }`; toasts use global **`m3-toast`** (do not reintroduce `cyber-toast`)
- [ ] Brand motion: keep **`ivap-brand-motion`** on `<html>`; add glow/scan only via **`brand-motion.scss`** — not by reverting surfaces to glass blur
- [ ] List row initials / hub icons → **`ivap-avatar-initial`** / **`ivap-icon-tile-accent`** (not gradient circles)
- [ ] No per-feature `.mat-mdc-*` overrides — extend global theme files if needed
- [ ] Shape/elevation/motion: use **`--ivap-m3-*`** tokens (see § M3 design tokens) — no ad-hoc `12px` / `0.22s ease`
- [ ] Verify dark + light via ThemeService toggle
```

## Surface tiers

| Class | Use for | Avoid |
|-------|---------|--------|
| **`.ivap-panel`** | One outer shell per section, card grid wrapper, table container, filter panel | Stacking `glass-panel-strong` + `page-panel` + inline `--bg-card` on the same element |
| **`.kpi-accent-card`** | KPI tiles via **`app-statistics-card`** — **`--mat-sys-surface-container`** + accent bottom line; glow hover when **`ivap-brand-motion`** | Using `.ivap-panel` for KPI tiles; duplicating `mat-card` KPI markup |
| **`.glass-inset-row`** | Nested rows inside a panel (sidebar blocks, sub-lists) | Top-level page sections |
| **`.ivap-media-stage`** | Map/stream viewport inside a panel (opaque; hides panel top accent) | Full-page chrome |
| **`.ivap-panel`** | Drawers (notification, side), command palette, list/table shells | Stacking `glass-panel-strong` + `page-panel` on the same node |

Definition: `.ivap-panel` styling from **`ivap-m3-native-zone`** + `page-glass.scss`. Landing/auth use **`ivap-m3-native`** + M3 panel tokens; motion layer via **`brand-motion.scss`**.

## Page width & margins (tenant / superadmin)

All routes render inside **`.ivap-page-shell`** in `tenant-layout` / `superadmin-layout` (wraps `<router-outlet>`).

| Rule | Value |
|------|--------|
| Max width | **1600px** (same as dashboard) |
| Alignment | `margin-inline: auto` (centered on wide monitors) |
| Horizontal padding | `0.75rem` → `1.25rem` (sm) → `1.5rem` (md+) |

**Hub layouts** (`ivap-section-page` + section rail): no extra `max-w-*` / `mx-auto` on the layout root — the shell already constrains width. **Live stream** (`ivap-section-page--stream`) breaks out to full content width.

Flat list pages (Pipelines, Events, …): root `div` ใช้ **`.ivap-page-stack`** (gap `--ivap-m3-space-section`) — อย่าใส่ `p-4`/`p-6`/`p-8` ซ้ำบน root (shell `#main-content` มี `p-6` แล้ว) · อย่าเพิ่ม `max-w-[1600px] mx-auto px-*` ต่อหน้า

### Layout utilities

| Class | Role |
|-------|------|
| **`.ivap-panel-body`** | Inner padding ของ panel/card/table shell — ใช้คู่ `.ivap-panel` แทน `p-4 sm:p-6 md:p-8` |
| **`.ivap-page-stack`** | Vertical rhythm ระหว่าง header / filter / content บนหน้า list/hub |
| **`.ivap-page-narrow`** | Form column แคบ (`max-width: 42rem`) — Profile, settings form, enrollment |

```html
<div class="ivap-m3-native ivap-page-stack">
  <app-page-header titleKey="…" subtitleKey="…" />
  <div class="ivap-panel ivap-panel-body">…</div>
</div>
```

**Nested panels:** `.app-page-content .ivap-panel .ivap-panel` is de-emphasized (lighter glass, no double accent line).

### Layout audit checklist (H11–H14)

| # | Check |
|---|--------|
| H11 | Root ไม่มี `p-4`/`p-6`/`p-8` ซ้อน shell — ใช้ `.ivap-page-stack` |
| H12 | Panel padding = `.ivap-panel-body` (ไม่ใช้ responsive `p-*` ad-hoc) |
| H13 | List/hub header = `app-page-header` (ยกเว้น dashboard, live-stream compact, detail-header pages) |
| H14 | ไม่ซ้อน `card` + `.ivap-panel` บน element เดียวกัน |

Gate: `node frontend/scripts/layout-audit.mjs` (warnings สำหรับ anti-patterns)

## KPI row (standard)

Use **`app-kpi-grid`** + **`app-statistics-card`** on every page that shows summary metrics (Dashboard, Events, Analytics, Face Monitor, AI Studio lists, Playground, AI Models, Camera Health). Do not hand-roll `mat-card` KPI rows or legacy `.stat-card` (tailwind).

```html
<app-kpi-grid [cols]="4">
  <app-statistics-card
    tone="cyan"
    icon="videocam"
    [label]="'DASHBOARD.STAT_CAMERAS_LABEL' | translate"
    [value]="cameraCount()"
    [hint]="'DASHBOARD.STAT_CAMERAS_HINT' | translate"
    [progressPct]="cameraProgressPct()"
    link="/app/cameras"
  />
</app-kpi-grid>
```

| Input | Notes |
|-------|--------|
| `tone` | `cyan` \| `green` \| `orange` \| `purple` \| `blue` \| `magenta` \| `red` — drives accent line + icon tile |
| `hint` | Muted subline (replaces deprecated `subtitle`) |
| `progressPct` | Optional bar (dashboard-style) |
| `link` | Optional `routerLink` + chevron |
| `[kpi-header]` | Projected badge row (e.g. pipeline LIVE) |

Components: `shared/components/kpi-grid/`, `shared/components/statistics-card/`. **`app-statistics-card`** shell: `kpi-accent-card kpi-accent-card--{tone}` + **`--mat-sys-surface-container`** / **`--mat-sys-outline-variant`** in `statistics-card.component.scss`. Tone accents: `page-glass.scss`.

**Clickable KPI filters (Pipelines, Events):** wrap card ด้วย **`<button type="button" class="ivap-kpi-filter-btn">`** — คลิก toggle status filter; focus ring ใน `ivap-banners.scss`. อย่าใส่ `routerLink` บนการ์ดที่ใช้เป็นตัวกรอง

**Bulk selection bar (Pipelines):** ปุ่ม Start/Stop/Duplicate/Delete ใช้ **`ivap-bulk-action`** + modifier **`--success` / `--muted` / `--danger`** (`shared/styles/ivap-banners.scss`)

## Pagination (`app-ivap-paginator`)

Use **`app-ivap-paginator`** on every server- or client-paginated list — do not drop raw `mat-paginator` on feature pages.

```html
<!-- Server-side (API skip/limit) -->
<app-ivap-paginator
  [length]="total()"
  [pageSize]="pageSize"
  [pageIndex]="pageIndex()"
  (page)="onPage($event)"
/>

<!-- Table footer (inside `.ivap-panel` table) -->
<app-ivap-paginator variant="bar" … />

<!-- Card grid (e.g. Events cards) -->
<app-ivap-paginator
  [pageSizeOptions]="cardPageSizeOptions"
  …
/>
```

| Variant | Use |
|---------|-----|
| `panel` (default) | Standalone footer below list/grid — M3 shell (`--mat-sys-surface-container`) |
| `bar` | Flush strip under `mat-table` |
| `inline` | Minimal chrome when nested |

**Page size presets** (`ivap-paginator.constants.ts`): `IVAP_DEFAULT_PAGE_SIZE_OPTIONS` `[10,20,50,100]`, `IVAP_CARD_PAGE_SIZE_OPTIONS` `[12,20,50]`, `IVAP_ADMIN_PAGE_SIZE_OPTIONS` `[10,25,50,100]`, `IVAP_PLAYBACK_PAGE_SIZE_OPTIONS` `[10,20,50]`.

**i18n:** `MatPaginatorIntl` → `IvapPaginatorIntlService` (`PAGINATOR.*` in `en.json` / `th.json`). Registered in `app.config.ts`.

**Client-side `MatTableDataSource`:** template ref + `matPaginator()` from the wrapper:

```typescript
@ViewChild('companyPaginator') private wrap?: IvapPaginatorComponent;
private wireClientPaginator(): void {
  const inner = this.wrap?.matPaginator();
  if (inner) this.dataSource.paginator = inner;
}
```

Component: `shared/components/ivap-paginator/`; global styles in `ivap-paginator.component.scss`.

## Form fields (`IvapFormFieldDirective`)

Apply **`ivapField`** on **`mat-form-field`** directly. **Do not** use `<app-ivap-form-field>` or any wrapper component around `mat-form-field` — Angular Material looks up `MatFormFieldControl` via `@ContentChild` on the field’s **direct** children; a wrapper breaks detection and causes runtime errors (`mat-form-field must contain a MatFormFieldControl`, broken labels on `/app/events` filters).

The directive (`selector: mat-form-field[ivapField]`) sets **`appearance="outline"`**, **`subscriptSizing="dynamic"`**, host classes (`dense-field`, `!mb-0` for toolbar), and optional width Tailwind via **`[ivapFieldWidth]`**.

**Labels are mandatory (audit rule `field-no-label`):** every `mat-form-field` must contain a **`<mat-label>`** — for `mat-select` there is no placeholder fallback, so a label-less select shows only its value and the user cannot tell what it filters. Text inputs may additionally use `placeholder` for an example value, but never *instead of* the label (search boxes with an icon + placeholder are the one accepted exception). `ui-audit.mjs` flags violations as `field-no-label`.

**Tailwind `min-w-*` does not work on `mat-form-field` (gotcha):** Tailwind utilities live in `@layer utilities` and lose to Material's unlayered `.mat-mdc-form-field { min-width: 0 }` — a field guarded only by `sm:min-w-[200px]` collapses to 0px in a tight toolbar (bug found on `/app/cameras/list`). The unlayered guard in `material-alignment.scss` (`.ivap-filter-toolbar .mat-mdc-form-field-type-mat-input.dense-field { min-width: min(12.5rem, 100%) }`) keeps toolbar text fields usable; rely on it plus `flex-wrap` on the toolbar instead of Tailwind `min-w-*`.

```html
<div class="ivap-filter-toolbar">
  <mat-form-field ivapField="toolbar" [ivapFieldWidth]="fieldWidthSm">
    <mat-label>{{ 'CAMERAS.FILTER_PROTOCOL' | translate }}</mat-label>
    <mat-select [value]="filter()" (valueChange)="filter.set($event)">…</mat-select>
  </mat-form-field>
</div>
```

```typescript
// feature.component.ts — import directive + Material modules for projected controls
import { IvapFormFieldDirective } from '../../shared/components/ivap-form-field/ivap-form-field.directive';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatSelectModule } from '@angular/material/select';
import { MatInputModule } from '@angular/material/input';
import {
  IVAP_FIELD_WIDTH_FILTER_SM,
  IVAP_FIELD_WIDTH_FILTER_SEARCH_FLEX,
} from '../../shared/components/ivap-form-field/ivap-form-field.constants';

@Component({
  imports: [IvapFormFieldDirective, MatFormFieldModule, MatSelectModule, MatInputModule, …],
})
export class ExampleListComponent {
  readonly fieldWidthSm = IVAP_FIELD_WIDTH_FILTER_SM;
  readonly fieldWidthSearchFlex = IVAP_FIELD_WIDTH_FILTER_SEARCH_FLEX;
}
```

| Input | Use |
|-------|-----|
| `ivapField="toolbar"` | Inside **`.ivap-filter-toolbar`** — 40px row, `dense-field`, no extra bottom margin |
| `ivapField="form"` (default) | Standalone filters / **`app-form-field`** helper |
| `ivapField="dialog"` | Full-width fields in `mat-dialog` |
| `[ivapFieldWidth]` | Tailwind width classes from constants (space-separated string) |
| `[ivapFieldInline]="true"` | Inline block + auto width (e.g. sort select beside icon button) |

| Variant | Typical width constant |
|---------|-------------------------|
| Search (flex) | `IVAP_FIELD_WIDTH_FILTER_SEARCH` / `IVAP_FIELD_WIDTH_FILTER_SEARCH_FLEX` |
| Narrow select | `IVAP_FIELD_WIDTH_FILTER_SM`, `IVAP_FIELD_WIDTH_FILTER_XS` |
| Medium / pipeline | `IVAP_FIELD_WIDTH_FILTER_MD`, `IVAP_FIELD_WIDTH_FILTER_LG` |
| Saved views | `IVAP_FIELD_WIDTH_SAVED_VIEW` |
| Dialog / settings | `IVAP_FIELD_WIDTH_FULL` |

Full list: `shared/components/ivap-form-field/ivap-form-field.constants.ts` — **do not** duplicate width strings in templates.

**Reactive forms helper:** **`app-form-field`** (label + `FormControl`) uses `mat-form-field ivapField="form"` internally.

### Focus ring vs Material outline (gotcha)

Global keyboard focus in **`app/core/theme/tokens.scss`**:

```scss
:focus-visible {
  outline: none;
  box-shadow: var(--ring-focus);
}
```

On **`mat-form-field`** (outline via `ivapField`), keyboard focus on the inner `input`/`textarea`/`mat-select` trigger also gets `--ring-focus` → **double border (กรอบซ้อน)**: outer `mdc-notched-outline` + inner cyan ring. Usually visible **only while focused**, not at idle.

**Repo fix (keep when touching focus styles):**

```scss
.mat-mdc-form-field .mat-mdc-input-element:focus-visible,
.mat-mdc-form-field .mat-mdc-form-field-input-control:focus-visible {
  box-shadow: none;
  border-radius: 0;
}
```

Material already signals focus via **`--mat-form-field-outlined-focus-outline-color`** on the notch. Suffix/prefix **`mat-icon-button`** controls still use the global ring.

**Do not:**

- Re-add `.mat-mdc-form-field .mdc-text-field { background-color: var(--mat-form-field-filled-container-color) }` for **all** fields in `styles.scss` — outlined fields must stay **transparent** (Material + **`ivap-m3-native-zone`** handle filled vs outline).
- Add per-page `.mat-mdc-*` focus or background overrides — extend `tokens.scss` / `material-theme.scss` instead.

**Opt-out elsewhere:** `data-no-ring` or class **`.no-focus-ring`** on any non–form-field control that should skip `--ring-focus`.

### Tenant form save (UI ↔ DB)

เมื่อฟอร์ม tenant มีฟิลด์ที่ API รองรับ ต้องส่งครบทั้ง **create** และ **update** (อย่าให้ create path สั้นกว่า update):

| Pattern | ตัวอย่าง |
|---------|----------|
| Dialog create = update fields | Camera: `is_active`, `external_id`, `tags` ใน `POST /cameras` |
| Explicit null ลบ JSONB key | Settings notifications: `telegram: null`, `discord_webhook_url: null` — backend pop key |
| Self-service ไม่ใช้ admin permission | Profile `full_name` → **`PUT /users/me`** ไม่ใช่ `PUT /users/{id}` |
| Edit-only fields | Location `is_active` — toggle เฉพาะ edit dialog |

Shared settings state: `SettingsPageService.saveNotifications()` — **ห้าม** `...prevCh` merge ที่ทำให้เคลียร์ channel ใน UI ไม่ลบใน DB. ดู skill `ivap-full-stack` §8.

**Migrated list/toolbar pages (reference):** events, pipelines, cameras, users, analytics, playback, algorithms, AI Studio lists, company AI models, face-monitor, live-hub, video-wall, superadmin audit/platform users, `date-range-filter`, `saved-views-bar`.

**Legacy alias:** `IvapFormFieldComponent` re-exports the directive only — no template tag; prefer `IvapFormFieldDirective` in imports.

Toolbar alignment: `shared/styles/material-alignment.scss` (`.ivap-filter-toolbar .dense-field`).

## Detection toasts (live events)

- **Position:** top-right under the app header (`toast-top-right` + `#toast-container` in `styles.scss`; requires `@import 'ngx-toastr/toastr'`).
- **API:** `DetectionAlertService.showDetectionToast()` with `EVENT_DETECTION_TOAST_CONFIG` (`core/config/event-toast.config.ts`) — class `m3-toast--event` (+ `m3-toast--event-media` when `snapshot_url` is present), HTML body from `buildDetectionToastHtml()` (`core/utils/event-toast-message.ts`) with list thumbnail + full-image fallback, slide-in animation, primary accent, tap opens event detail.
- **Duration:** default 9 seconds. Tenant admins set `toast_seconds` and optional `toast_by_type` on `/app/settings/notifications` (`GET/PUT /settings/sound-registry`). Resolution: per-type override → tenant default → 9s. `extendedTimeOut` stays one third of `timeOut`. Other toasts (login, errors, save confirmations, video-wall stream timeout) keep their own durations.
- **Global defaults:** `provideToastr` in `app.config.ts` spreads **`APP_M3_TOASTR_DEFAULTS`** (`toast-top-right`, `m3-toast` skin for success/error/warning/info).
- **Skipped routes (toast only):** `/app/dashboard`, `/app/command-center/wall`, legacy `/app/live/wall` / `/app/video-wall` — Wall มี event sidebar ของตัวเอง (เสียง + a11y ยังเล่น); อย่า toast ซ้ำ

## Toolbar layout (40px row)

| Class | Role |
|-------|------|
| **`.ivap-filter-toolbar`** | Filter row: `mat-form-field` (`subscriptSizing="dynamic"`), toggles, search — target height **2.5rem** |
| **`.ivap-page-toolbar`** | Header actions: stroked buttons, icon buttons, view toggle, column menu |
| **`.ivap-table-toolbar`** | `app-data-table-toolbar` wrapper |

Alignment SCSS: `frontend/src/app/shared/styles/material-alignment.scss` (imported from `styles.scss`).

## Segmented controls (`mat-button-toggle`)

### Standard view switch — `app-view-toggle`

Component: `frontend/src/app/shared/components/view-toggle/`.

```html
<app-view-toggle
  [value]="viewMode()"
  [options]="viewToggleOptions"
  (valueChange)="setViewMode($event)"
/>
```

```typescript
import { ViewToggleComponent } from '../../shared/components/view-toggle/view-toggle.component';
import { IVAP_VIEW_LIST_GRID } from '../../shared/components/view-toggle/view-toggle.presets';

readonly viewToggleOptions = IVAP_VIEW_LIST_GRID;

setViewMode(mode: string): void {
  this.viewMode.set(mode as 'table' | 'grid');
}
```

**Presets** (`view-toggle.presets.ts`):

| Export | Values | Pages (examples) |
|--------|--------|------------------|
| `IVAP_VIEW_LIST_GRID` | table \| grid | Cameras |
| `IVAP_VIEW_TABLE_GRID` | table \| grid | Pipelines |
| `IVAP_VIEW_CARDS_TABLE` | cards \| table | AI models |
| `IVAP_VIEW_CARDS_TABLE_DATASET` | cards \| table | Dataset list |
| `IVAP_VIEW_CARDS_TABLE_TRAINING` | cards \| table | Training list |
| `IVAP_VIDEO_WALL_LAYOUT` | 1x1 \| 2x2 \| 3x3 | Video wall (text) |
| `IVAP_VIDEO_WALL_EVENT_FILTER` | wall \| all | Video wall (text) |

Icon-only presets auto-apply **`ivap-toggle-group--icon`** (square 40×40 cells).

### Text / filter toggles

Add class **`ivap-toggle-group`** on `mat-button-toggle-group` (date presets use `preset-toggle ivap-toggle-group`).

Do **not** rely on Material’s default checked-state `padding-left` for selection checkbox — global reset lives under `.ivap-toggle-group` in `material-alignment.scss`.

## Theme tokens (dark + light)

Core palette: `--text-*`, `--accent-*`, `--glass-*`, `--border-color` in `frontend/src/styles.scss`.

**Toggle-specific** (both themes):

- `--toggle-track-bg`, `--toggle-track-border`, `--toggle-divider`
- `--toggle-segment-fg`, `--toggle-segment-hover-bg`
- `--toggle-segment-checked-bg`, `--toggle-segment-checked-fg`, `--toggle-segment-checked-glow`

Checked segment: cyan tint + inset border; icon mode adds subtle glow.

## Buttons in toolbars

Inside **`.ivap-app-shell`** (tenant/superadmin):

| Pattern | Classes / element |
|---------|---------------------|
| Primary with label | **`mat-flat-button color="primary"`** |
| Secondary with label | **`mat-stroked-button`** in **`.ivap-page-toolbar`** |
| Icon-only | **`mat-icon-button`** (semantic icon color) |
| Inline table actions | **`mat-icon-button`** |

**Landing / auth:** same M3 buttons (`mat-flat-button` / `mat-stroked-button` on **`ivap-m3-native`** panels). Decorative motion (scan line, orbs) comes from **`html.ivap-brand-motion`** — not `btn-cyber-*` gradient classes.

## Anti-patterns

- Hardcoded `rgba(6, 182, 212, …)` or `#141b2d` in feature components — use `var(--*)` or `color-mix(in srgb, var(--accent-cyan) …)`.
- Raw `mat-button-toggle-group` for grid/table view — use **`app-view-toggle`** + preset.
- `mat-button-toggle` without **`ivap-toggle-group`** on filter bars (inherits wrong Material colors).
- `@apply icon-tile` in component SCSS (Tailwind v4 build error).
- `style="background: var(--bg-card)"` on section shells — use **`.ivap-panel`** once per block.

## Live / stream areas

Player chrome and video stages use **`--media-viewport-bg`**, **`bg-stream-stage`**, **`ivap-media-stage`** — not full glass on the JPEG canvas.

## Settings navigation (no tabs)

`/app/settings` uses **`SettingsLayoutComponent`**: **section rail left** (`app-settings-nav` in `ivap-panel`, `nav-sidebar-link` + `nav-active`, sticky on `lg+`), **content right**. Empty path redirects to **`notifications`**. Tenant sidebar keeps a single **Settings** link (no nested section links).

| Route | Notes |
|-------|--------|
| `/app/settings` | Redirects to `notifications` |
| `/app/settings/notifications` | All tenants |
| `/app/settings/ai` | All tenants |
| `/app/settings/security` | `settings:write` |
| `/app/settings/worker` | `models:write` |
| `/app/settings/enterprise` | `settings:write` |
| `/app/settings/api-keys` | `settings:write` |
| `/app/settings/data-exports` | `settings:write` |
| `/app/settings/delivery-logs` | `settings:write` |
| `/app/settings/integration` | `data_integration` flag + integration/settings write |

**Files (under `frontend/src/app/features/settings/`):**

| File | Role |
|------|------|
| `settings.routes.ts` | Child routes + guards |
| `settings-layout.component.*` | Page header + rail + `<router-outlet>` |
| `settings-nav.component.*` | Left section rail |
| `settings-page.service.ts` | Shared forms, permissions, API calls |
| `settings.guards.ts` | `settingsPermissionGuard`, `settingsIntegrationGuard` |
| `settings-{section}.component.*` | One lazy component per route |
| `settings-section-header.component.ts` | Section `h2` title |
| `*-panel.component.*` | Enterprise / integration / exports embeds |

Shared state: `SettingsPageService`; **`UnsavedChangesGuard`** on layout. Rail + shell: **`ivap-section-rail`** / **`ivap-section-shell`** (global `section-rail.scss`, `section-shell.scss`). Breadcrumb segments: `AppBreadcrumbComponent` → `settingsSubSeg`.

## AI Studio navigation (no sidebar nesting)

`/app/ai-studio` mirrors Settings: **`AiStudioLayoutComponent`** + left **`app-ai-studio-nav`** (`ivap-panel`, `nav-active`), content right. Guard: **`aiStudioFeatureGuard`** on layout route. Default redirect → **`playground`**. Tenant sidebar: single **AI Studio** link (`TENANT_NAV.AI_STUDIO_LABEL`).

| Route | Notes |
|-------|--------|
| `/app/ai-studio` | Redirects to `playground` |
| `/app/ai-studio/playground` | Playground |
| `/app/ai-studio/datasets` | Dataset list |
| `/app/ai-studio/datasets/:id` | Dataset detail (datasets nav stays active) |
| `/app/ai-studio/datasets/:id/annotate/:imageIndex` | Annotation editor |
| `/app/ai-studio/training` | Training jobs list |
| `/app/ai-studio/training/:id` | Job detail |
| `/app/ai-studio/compare` | Compare latest completed evaluations of two models. Same-key version compare is the button on `/app/ai-models`. |
| `/app/ai-studio/drift-alerts` | Drift alerts |

**Files:** `ai-studio.routes.ts`, `ai-studio-layout.component.*`, `ai-studio-nav.component.*`, `ai-studio-section-header.component.ts`, section lazy components under `playground/`, `datasets/`, `training/`, `compare/`, `drift-alerts/`. Rail + shell: **`ivap-section-rail`** (purple header tile) / **`ivap-section-shell`**. Breadcrumb: `AppBreadcrumbComponent` → `aiStudioSubSeg`.

## Shared section rail (DRY)

Global classes in **`frontend/src/app/shared/styles/section-rail.scss`** + **`section-shell.scss`** (imported from `styles.scss`):

- **`.ivap-section-rail`** — left (desktop) / horizontal scroll (mobile) nav inside `ivap-panel`
- **`.ivap-section-shell`** — layout: rail + content column
- Optional **`app-section-header`** — section `h2` + projected `[titleExtra]` / `[actions]`

Settings, AI Studio, Live, Cameras, and Superadmin ops all use **`ivap-section-rail`** + **`ivap-section-shell`**; avoid duplicating rail/shell SCSS in feature folders.

## Tenant sidebar (primary nav)

Group **`TENANT_NAV.GROUP_LIVE_PLAYBACK`** (ไปป์ไลน์ & ดูสด): **Pipelines** → **Live monitor** → **Events** (badge). ไม่มีลิงก์แยก playback / video-wall ใน sidebar — ใช้ Live hub section rail แทน.

**Active state** (`TenantLayoutComponent.isNavItemActive`) — ไม่ใช้ `routerLinkActive` ธรรมดาสำหรับ Live/Pipelines:

| URL | Sidebar highlight |
|-----|-------------------|
| `/app/pipelines` (+ child paths) | **Pipelines** |
| `/app/live/{uuid}` (pipeline stream) | **Pipelines** (ไม่ใช่ Live monitor) |
| `/app/command-center`, `/app/command-center/map`, `/wall` | **Command Center** (Map \| Wall) |
| `/app/live`, `/app/live/overview`, `wall` (redirects), `playback` | **Live monitor** (playback + redirects) |
| `/app/events` | **Events** |

Helpers: **`core/utils/live-route-url.ts`** (`isLivePipelineStreamUrl`, `isLiveHubSectionUrl`). ลงทะเบียน static segments (`overview`, `wall`, `playback`) ก่อน `:pipelineId` ใน **`live.routes.ts`**.

## Command Center (Map \| Wall)

`/app/command-center` — shell **`CommandCenterComponent`** (แท็บ Map \| Wall ใน header) + child routes. **Playback ไม่รวมใน viewport นี้** — คง `/app/live/playback` + deep link จาก incident (`?camera_id=&start_date=`).

| Route | Notes |
|-------|--------|
| `/app/command-center` | Redirect → `map` |
| `/app/command-center/map` | **`CommandCenterMapComponent`** — geo/plan, alerts, thumbs (สูงสุด 4 live WS) |
| `/app/command-center/wall` | **`VideoWallComponent`** (lazy จาก `app.routes` — หลีกเลี่ยง cross-feature import) |

**Files:** `features/command-center/command-center.component.*`, `command-center-map.component.*`, `docs/screens/command-center.md`.

## Live & playback hub

`/app/live` — **`LiveLayoutComponent`** + **`app-live-nav`** (`ivap-section-rail`). Default → **`wall`** (แล้ว redirect ไป Command Center Wall). **`/app/events`** stays a top-level sidebar item (badge). Legacy: `/app/video-wall` → `live/wall` → `/app/command-center/wall`; `/app/playback` → `live/playback`. Pipeline stream: **`/app/live/:pipelineId`** (UUID).

| Route | Notes |
|-------|--------|
| `/app/live` | Redirects to `wall` → Command Center Wall |
| `/app/live/overview` | Redirect → `/app/command-center/map` (ยุบรวม CC) |
| `/app/live/wall` | Redirect → `/app/command-center/wall` |
| `/app/live/playback` | Enterprise playback (deep link จาก CC incident) |
| `/app/live/:pipelineId` | **`LiveStreamComponent`** — **hub page-header + section rail hidden** (`liveStreamLayout` route data); full-width player |

**Live stream UX:** `app-media-player` — kind badge อยู่บนพื้นที่วิดีโอเท่านั้น (ไม่ทับแถบ `media-player-browser-ingest`); กล้อง browser ใช้ **`app-inline-browser-webcam-push`** `[compact]="true"` + canvas ซ่อน `drawTarget`. i18n **`LIVE_VIEW.FULLSCREEN`**, **`EXIT_FULLSCREEN`**, **`AUTO_FRAME`** (en + th).

**Route animation:** `injectRouteAnimationState()` ใน tenant/superadmin layout (หลีกเลี่ยง NG0100 จาก `ChildrenOutletContexts` ตอน nested routes).

**Files:** `features/live/live.routes.ts`, `live-layout.component.*`, `live-nav.component.ts`, `features/live-stream/`, `features/playback/`. Breadcrumb: `liveSubSeg`.

## Cameras hub

`/app/cameras` — **`CamerasLayoutComponent`** + **`app-cameras-nav`**. Default → **`list`**. **`/app/cameras/ingest/:feedId`** remains a sibling route (no hub chrome). Tenant sidebar: single **Cameras** link.

| Route | Notes |
|-------|--------|
| `/app/cameras` | Redirects to `list` |
| `/app/cameras/list` | Camera list / grid |
| `/app/cameras/health` | NOC camera health |
| `/app/cameras/ingest/:feedId` | Browser ingest (full page) |

**Files:** `features/cameras/cameras.routes.ts`, `cameras-layout.component.*`, `cameras-nav.component.ts`. Breadcrumb: `camerasSubSeg`.

## Superadmin operations hub

Ops pages keep URLs **`/superadmin/observability`**, **`/logs`**, **`/audit-logs`**, **`/feature-flags`**. Each route uses **`SuperadminOpsLayoutComponent`** + shared **`app-superadmin-ops-nav`** (wrapper + child `path: ''`). Superadmin sidebar: one **Operations** entry → observability (rail switches section).

**Files:** `superadmin-ops-layout.component.*`, `superadmin-ops-nav.component.ts`, `superadmin-ops.routes.ts` (`superadminOpsChild()`).

## Related rules

- Always-on: `.cursor/rules/angular-frontend-core.mdc`
- Deep dive: `.cursor/rules/angular-frontend.mdc`
- Checklist: `.cursor/skills/ivap-full-stack/SKILL.md` → **UI chrome checklist**
