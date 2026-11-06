# `@ivap/ui`

IVAP design-system library (Phase 3 first slice).

## Public API

```ts
import {
  EmptyStateComponent,
  ErrorStateComponent,
  PageHeaderComponent,
  ConfirmDialogComponent,
} from '@ivap/ui';
```

## Tokens

CSS custom properties are defined in `src/styles/tokens.scss` and the Material bridge in
`src/styles/material-theme.scss`. The app `styles.scss` still owns light/dark color palettes
(`--bg-*`, `--accent-*`); this lib owns spacing, radius, motion, focus, and M3 bridges.

Import via the style include path (`libs/ui/src/styles`) or the legacy stubs under
`apps/frontend/src/app/core/theme/`.

## Storybook

Stories for Button / Input / Dialog / EmptyState / PageHeader are planned. Until Storybook
preview wiring is completed for TranslateModule + Material, see `docs/design-tokens.md`.
