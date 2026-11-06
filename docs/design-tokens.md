# Design tokens & UI primitives (`@ivap/ui`)

Phase 3 first slice — foundations for UI/UX modernization.

## Library

- Nx lib: `frontend/libs/ui`
- Public import: `import { EmptyStateComponent, ErrorStateComponent, PageHeaderComponent, ConfirmDialogComponent } from '@ivap/ui'`
- Legacy `@app/shared/components/{empty-state,page-header,confirm-dialog}` paths re-export the lib so existing call sites keep compiling.

## CSS variables

Canonical primitives live in `frontend/libs/ui/src/styles/tokens.scss` and are loaded via
`stylePreprocessorOptions.includePaths` → `@use 'tokens'`.

| Group | Examples |
|-------|----------|
| Typography | `--font-body`, `--text-h1`…`--text-overline`, `--line-*` |
| Spacing | `--space-1`…`--space-10` (4px base) |
| Radius | `--radius-sm`…`--radius-pill`, `--ivap-m3-shape-*` |
| Elevation | `--shadow-*`, `--ivap-m3-elevation-*` |
| Motion | `--ivap-m3-motion-duration-*`, `--ease-*`, `--duration-*` |
| Focus | `--ring-focus`, `--ring-focus-soft` |
| Z-index | `--z-base`…`--z-popover` |

**Color palettes** (`--bg-*`, `--text-*`, `--accent-*`) stay in `apps/frontend/src/styles.scss`
(`:root` dark + `:root[data-theme='light']`) so theme chrome stays colocated.

Material bridge mixins: `frontend/libs/ui/src/styles/material-theme.scss`.

## Components in this slice

| Selector | Role |
|----------|------|
| `app-page-header` | List/hub page title + actions slots |
| `app-empty-state` | Empty list / filter-miss surface |
| `app-error-state` | Load failure + retry (new) |
| `app-confirm-dialog` | M3 confirm/cancel dialog |

Button / Input remain Angular Material (`mat-flat-button`, `mat-form-field` + `IvapFormFieldDirective`).
Document patterns here until Storybook stories land.

## Storybook (follow-up)

`@nx/storybook` + `@storybook/angular` are in `package.json`, but `apps/frontend/.storybook/preview.ts`
is empty (no TranslateModule / Material providers). Full stories for Button / Input / Dialog /
EmptyState / PageHeader are deferred — use this doc + the lib README until preview wiring is done.

## `prefers-reduced-motion`

Global gate in `tokens.scss`:

```scss
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after {
    animation-duration: 0.001ms !important;
    animation-iteration-count: 1 !important;
    transition-duration: 0.001ms !important;
    scroll-behavior: auto !important;
  }
}
```

Feature surfaces also short-circuit motion locally (landing hero, aurora backdrop, auth shell,
brand-motion, media-frame). Prefer CSS `@media (prefers-reduced-motion: reduce)` for
decorative motion; for JS-driven loops check `matchMedia('(prefers-reduced-motion: reduce)')`
before starting (see `landing-hero.component.ts`).

## Performance budgets

- Angular production budgets in `apps/frontend/project.json` (initial / main bundle soft warnings).
- Lighthouse CI soft gates: `frontend/.lighthouserc.cjs` (landing + login). Thresholds are
  intentionally lenient for first land — tighten after baseline metrics stabilize.
- Heavy libs: echarts via `provideEchartsCore` dynamic import; jspdf/xlsx via `export.service`
  dynamic import; leaflet dynamically imported inside `CgMapComponent` (CSS colocated).
  exceljs as an `xlsx` replacement is a follow-up (requires a dedicated dependency install).

## A11y smoke

`frontend/e2e/a11y-smoke.spec.ts` covers login, dashboard, pipelines, events, settings with
axe-core (vendored at `frontend/e2e/vendor/axe.min.js`) failing on **critical/serious** only.
