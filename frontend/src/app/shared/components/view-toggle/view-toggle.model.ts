/** One segment in {@link ViewToggleComponent}. */
export interface ViewToggleOption<T extends string = string> {
  value: T;
  /** Material icon — when set on every option, renders icon-only segments (`ivap-toggle-group--icon`). */
  icon?: string;
  /** ngx-translate key for segment label, tooltip, and aria-label. */
  labelKey: string;
}
