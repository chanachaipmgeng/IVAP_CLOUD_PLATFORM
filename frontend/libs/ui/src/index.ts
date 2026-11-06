/**
 * @ivap/ui — public design-system surface for presentational primitives.
 *
 * Tokens ship as CSS custom properties (see `styles/tokens.scss`).
 * Color themes remain in the app `styles.scss` so light/dark stay colocated
 * with global chrome; primitives + Material bridge live here.
 */
export { EmptyStateComponent } from './lib/empty-state/empty-state.component';
export { ErrorStateComponent } from './lib/error-state/error-state.component';
export { PageHeaderComponent } from './lib/page-header/page-header.component';
export {
  ConfirmDialogComponent,
  type ConfirmDialogData,
} from './lib/confirm-dialog/confirm-dialog.component';
