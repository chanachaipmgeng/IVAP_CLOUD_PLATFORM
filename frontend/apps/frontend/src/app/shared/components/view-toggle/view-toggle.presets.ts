import type { ViewToggleOption } from './view-toggle.model';

/** List icon + grid icon — table value first (cameras). */
export const IVAP_VIEW_LIST_GRID: readonly ViewToggleOption<'table' | 'grid'>[] = [
  { value: 'table', icon: 'view_list', labelKey: 'EVENTS.VIEW_TABLE' },
  { value: 'grid', icon: 'grid_view', labelKey: 'EVENTS.VIEW_CARDS' },
];

/** Table rows + grid — table value first (pipelines). */
export const IVAP_VIEW_TABLE_GRID: readonly ViewToggleOption<'table' | 'grid'>[] = [
  { value: 'table', icon: 'table_rows', labelKey: 'EVENTS.VIEW_TABLE' },
  { value: 'grid', icon: 'grid_view', labelKey: 'EVENTS.VIEW_CARDS' },
];

/** Cards + table — cards value first (AI models). */
export const IVAP_VIEW_CARDS_TABLE: readonly ViewToggleOption<'cards' | 'table'>[] = [
  { value: 'cards', icon: 'grid_view', labelKey: 'COMPANY_AI_MODELS.VIEW_CARDS' },
  { value: 'table', icon: 'table_rows', labelKey: 'COMPANY_AI_MODELS.VIEW_TABLE' },
];

export const IVAP_VIEW_CARDS_TABLE_EVENTS: readonly ViewToggleOption<'cards' | 'table'>[] = [
  { value: 'cards', icon: 'grid_view', labelKey: 'EVENTS.VIEW_CARDS' },
  { value: 'table', icon: 'table_rows', labelKey: 'EVENTS.VIEW_TABLE' },
];

export const IVAP_VIEW_CARDS_TABLE_DATASET: readonly ViewToggleOption<'cards' | 'table'>[] = [
  { value: 'cards', icon: 'grid_view', labelKey: 'AI_STUDIO.DATASET_VIEW_CARDS' },
  { value: 'table', icon: 'table_rows', labelKey: 'AI_STUDIO.DATASET_VIEW_TABLE' },
];

export const IVAP_VIEW_CARDS_TABLE_TRAINING: readonly ViewToggleOption<'cards' | 'table'>[] = [
  { value: 'cards', icon: 'grid_view', labelKey: 'AI_STUDIO.TRAINING_VIEW_CARDS' },
  { value: 'table', icon: 'table_rows', labelKey: 'AI_STUDIO.TRAINING_VIEW_TABLE' },
];

export const IVAP_VIDEO_WALL_LAYOUT: readonly ViewToggleOption<'1x1' | '2x2' | '3x3'>[] = [
  { value: '1x1', labelKey: 'VIDEO_WALL.LAYOUT_1x1' },
  { value: '2x2', labelKey: 'VIDEO_WALL.LAYOUT_2x2' },
  { value: '3x3', labelKey: 'VIDEO_WALL.LAYOUT_3x3' },
];

export const IVAP_VIDEO_WALL_EVENT_FILTER: readonly ViewToggleOption<'wall' | 'all'>[] = [
  { value: 'wall', labelKey: 'VIDEO_WALL.FILTER_WALL' },
  { value: 'all', labelKey: 'VIDEO_WALL.FILTER_ALL' },
];
