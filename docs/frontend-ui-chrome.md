# Frontend UI chrome (glass theme + toolbars)

Tenant/superadmin app shell uses **frosted glass** surfaces, **semantic CSS variables**, and shared toolbar/toggle patterns. Theme switch: `ThemeService` → `document.documentElement.dataset.theme` (`dark` default, `light` via `data-theme='light'`).

## Surface tiers

| Class | Use for | Avoid |
|-------|---------|--------|
| **`.ivap-panel`** | One outer shell per section, card grid wrapper, table container, filter panel | Stacking `glass-panel-strong` + `page-panel` + inline `--bg-card` on the same element |
| **`.kpi-accent-card`** + **`.glass-panel`** | Dashboard/analytics KPI tiles (accent bottom line) | Using `.ivap-panel` for small stat cards |
| **`.glass-inset-row`** | Nested rows inside a panel (sidebar blocks, sub-lists) | Top-level page sections |
| **`.ivap-media-stage`** | Map/stream viewport inside a panel (opaque; hides panel top accent) | Full-page chrome |
| **`.glass-panel-strong` only** | Drawers, command palette (no `.page-panel`) | New list/table pages — prefer `.ivap-panel` |

Definition: `frontend/src/styles.scss` (`.ivap-panel` extends glass + cyber-border-hover + page-panel). Details: `frontend/src/app/shared/styles/page-glass.scss`.

**Nested panels:** `.app-page-content .ivap-panel .ivap-panel` is de-emphasized (lighter glass, no double accent line).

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

| Pattern | Classes |
|---------|---------|
| Primary with label | `btn-cyber-primary` (+ `btn-cyber-sm` in cards) |
| Secondary with label | `btn-cyber-secondary` — use `ivap-page-toolbar`; icons without extra `mr-1` when alignment SCSS handles gap |
| Icon-only outline | `mat-icon-button` + **`btn-cyber-icon-outline`** (not stroked + icon-only) |
| Inline table actions | `mat-icon-button` + semantic icon color |

## Anti-patterns

- Hardcoded `rgba(6, 182, 212, …)` or `#141b2d` in feature components — use `var(--*)` or `color-mix(in srgb, var(--accent-cyan) …)`.
- Raw `mat-button-toggle-group` for grid/table view — use **`app-view-toggle`** + preset.
- `mat-button-toggle` without **`ivap-toggle-group`** on filter bars (inherits wrong Material colors).
- `@apply icon-tile` in component SCSS (Tailwind v4 build error).
- `style="background: var(--bg-card)"` on panels that should be glass — use **`.ivap-panel`**.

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

Shared state: `SettingsPageService`; **`UnsavedChangesGuard`** on layout. Rail styles: `settings-nav.component.scss`. Breadcrumb segments: `AppBreadcrumbComponent` → `settingsSubSeg`.

## Related rules

- Always-on: `.cursor/rules/angular-frontend-core.mdc`
- Deep dive: `.cursor/rules/angular-frontend.mdc`
- Checklist: `.cursor/skills/ivap-full-stack/SKILL.md` → **UI chrome checklist**
