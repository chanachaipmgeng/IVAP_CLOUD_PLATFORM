export type LandingAccent = 'cyan' | 'purple' | 'green' | 'amber';

export interface LandingSolution {
  id: string;
  icon: string;
  color: LandingAccent;
  titleKey: string;
  subKey: string;
  tagKeys: string[];
}

export interface LandingFeature {
  id: string;
  icon: string;
  color: LandingAccent;
  titleKey: string;
  subKey: string;
  mockLabelKey: string;
  /** Optional screenshot under `assets/landing/` (Phase B). */
  imageUrl?: string;
}

export interface LandingStep {
  titleKey: string;
  subKey: string;
}

export const LANDING_FEATURES: LandingFeature[] = [
  {
    id: 'live',
    icon: 'smart_display',
    color: 'cyan',
    titleKey: 'LANDING.FEATURE_LIVE_TITLE',
    subKey: 'LANDING.FEATURE_LIVE_SUB',
    mockLabelKey: 'LANDING.MOCK_LIVE',
    imageUrl: '/assets/landing/live-stream.png',
  },
  {
    id: 'face',
    icon: 'face',
    color: 'green',
    titleKey: 'LANDING.FEATURE_FACE_TITLE',
    subKey: 'LANDING.FEATURE_FACE_SUB',
    mockLabelKey: 'LANDING.MOCK_FACE',
    imageUrl: '/assets/landing/face-monitor.png',
  },
  {
    id: 'dashboard',
    icon: 'dashboard',
    color: 'amber',
    titleKey: 'LANDING.FEATURE_DASHBOARD_TITLE',
    subKey: 'LANDING.FEATURE_DASHBOARD_SUB',
    mockLabelKey: 'LANDING.MOCK_DASHBOARD',
    imageUrl: '/assets/landing/dashboard.png',
  },
  {
    id: 'analytics',
    icon: 'grid_on',
    color: 'cyan',
    titleKey: 'LANDING.FEATURE_ANALYTICS_TITLE',
    subKey: 'LANDING.FEATURE_ANALYTICS_SUB',
    mockLabelKey: 'LANDING.MOCK_ANALYTICS',
    imageUrl: '/assets/landing/analytics.png',
  },
  {
    id: 'studio',
    icon: 'model_training',
    color: 'purple',
    titleKey: 'LANDING.FEATURE_STUDIO_TITLE',
    subKey: 'LANDING.FEATURE_STUDIO_SUB',
    mockLabelKey: 'LANDING.MOCK_STUDIO',
    imageUrl: '/assets/landing/ai-studio.png',
  },
  {
    id: 'models',
    icon: 'psychology',
    color: 'purple',
    titleKey: 'LANDING.FEATURE_MODELS_TITLE',
    subKey: 'LANDING.FEATURE_MODELS_SUB',
    mockLabelKey: 'LANDING.MOCK_MODELS',
    imageUrl: '/assets/landing/ai-models.png',
  },
];

export const LANDING_STEPS: LandingStep[] = [
  { titleKey: 'LANDING.STEP_1_TITLE', subKey: 'LANDING.STEP_1_SUB' },
  { titleKey: 'LANDING.STEP_2_TITLE', subKey: 'LANDING.STEP_2_SUB' },
  { titleKey: 'LANDING.STEP_3_TITLE', subKey: 'LANDING.STEP_3_SUB' },
  { titleKey: 'LANDING.STEP_4_TITLE', subKey: 'LANDING.STEP_4_SUB' },
  { titleKey: 'LANDING.STEP_5_TITLE', subKey: 'LANDING.STEP_5_SUB' },
];

export const LANDING_SOLUTIONS: LandingSolution[] = [
  {
    id: 'manufacturing',
    icon: 'factory',
    color: 'cyan',
    titleKey: 'LANDING.SOL_MFG_TITLE',
    subKey: 'LANDING.SOL_MFG_SUB',
    tagKeys: ['LANDING.SOL_MFG_TAG1', 'LANDING.SOL_MFG_TAG2', 'LANDING.SOL_MFG_TAG3'],
  },
  {
    id: 'healthcare',
    icon: 'local_hospital',
    color: 'green',
    titleKey: 'LANDING.SOL_HEALTH_TITLE',
    subKey: 'LANDING.SOL_HEALTH_SUB',
    tagKeys: ['LANDING.SOL_HEALTH_TAG1', 'LANDING.SOL_HEALTH_TAG2', 'LANDING.SOL_HEALTH_TAG3'],
  },
  {
    id: 'logistics',
    icon: 'local_shipping',
    color: 'amber',
    titleKey: 'LANDING.SOL_LOG_TITLE',
    subKey: 'LANDING.SOL_LOG_SUB',
    tagKeys: ['LANDING.SOL_LOG_TAG1', 'LANDING.SOL_LOG_TAG2', 'LANDING.SOL_LOG_TAG3'],
  },
  {
    id: 'retail',
    icon: 'storefront',
    color: 'purple',
    titleKey: 'LANDING.SOL_RETAIL_TITLE',
    subKey: 'LANDING.SOL_RETAIL_SUB',
    tagKeys: ['LANDING.SOL_RETAIL_TAG1', 'LANDING.SOL_RETAIL_TAG2', 'LANDING.SOL_RETAIL_TAG3'],
  },
  {
    id: 'construction',
    icon: 'construction',
    color: 'amber',
    titleKey: 'LANDING.SOL_CONST_TITLE',
    subKey: 'LANDING.SOL_CONST_SUB',
    tagKeys: ['LANDING.SOL_CONST_TAG1', 'LANDING.SOL_CONST_TAG2', 'LANDING.SOL_CONST_TAG3'],
  },
  {
    id: 'smartcity',
    icon: 'location_city',
    color: 'purple',
    titleKey: 'LANDING.SOL_CITY_TITLE',
    subKey: 'LANDING.SOL_CITY_SUB',
    tagKeys: ['LANDING.SOL_CITY_TAG1', 'LANDING.SOL_CITY_TAG2', 'LANDING.SOL_CITY_TAG3'],
  },
];

/** Single capability inside a mega-menu column. */
export interface LandingNavItem {
  icon: string;
  labelKey: string;
  descKey: string;
}

/** A column of related capabilities in the "Platform" mega-menu. */
export interface LandingNavGroup {
  icon: string;
  color: LandingAccent;
  titleKey: string;
  items: LandingNavItem[];
}

/**
 * Platform capability map shown in the header "Platform" mega-menu.
 * Mirrors the screen groups documented in docs/product-hub.
 */
export const LANDING_NAV_GROUPS: LandingNavGroup[] = [
  {
    icon: 'monitor_heart',
    color: 'cyan',
    titleKey: 'LANDING.MENU_LIVE_TITLE',
    items: [
      { icon: 'smart_display', labelKey: 'LANDING.MENU_LIVE_OVERVIEW', descKey: 'LANDING.MENU_LIVE_OVERVIEW_DESC' },
      { icon: 'grid_view', labelKey: 'LANDING.MENU_LIVE_WALL', descKey: 'LANDING.MENU_LIVE_WALL_DESC' },
      { icon: 'history', labelKey: 'LANDING.MENU_LIVE_PLAYBACK', descKey: 'LANDING.MENU_LIVE_PLAYBACK_DESC' },
      { icon: 'face', labelKey: 'LANDING.MENU_FACE', descKey: 'LANDING.MENU_FACE_DESC' },
    ],
  },
  {
    icon: 'insights',
    color: 'green',
    titleKey: 'LANDING.MENU_ANALYTICS_TITLE',
    items: [
      { icon: 'dashboard', labelKey: 'LANDING.MENU_DASHBOARD', descKey: 'LANDING.MENU_DASHBOARD_DESC' },
      { icon: 'query_stats', labelKey: 'LANDING.MENU_ANALYTICS', descKey: 'LANDING.MENU_ANALYTICS_DESC' },
      { icon: 'notifications_active', labelKey: 'LANDING.MENU_EVENTS', descKey: 'LANDING.MENU_EVENTS_DESC' },
    ],
  },
  {
    icon: 'model_training',
    color: 'purple',
    titleKey: 'LANDING.MENU_AI_TITLE',
    items: [
      { icon: 'science', labelKey: 'LANDING.MENU_PLAYGROUND', descKey: 'LANDING.MENU_PLAYGROUND_DESC' },
      { icon: 'dataset', labelKey: 'LANDING.MENU_DATASETS', descKey: 'LANDING.MENU_DATASETS_DESC' },
      { icon: 'fitness_center', labelKey: 'LANDING.MENU_TRAINING', descKey: 'LANDING.MENU_TRAINING_DESC' },
      { icon: 'psychology', labelKey: 'LANDING.MENU_MODELS', descKey: 'LANDING.MENU_MODELS_DESC' },
    ],
  },
  {
    icon: 'tune',
    color: 'amber',
    titleKey: 'LANDING.MENU_CONFIG_TITLE',
    items: [
      { icon: 'videocam', labelKey: 'LANDING.MENU_CAMERAS', descKey: 'LANDING.MENU_CAMERAS_DESC' },
      { icon: 'account_tree', labelKey: 'LANDING.MENU_PIPELINES', descKey: 'LANDING.MENU_PIPELINES_DESC' },
      { icon: 'map', labelKey: 'LANDING.MENU_EMAP', descKey: 'LANDING.MENU_EMAP_DESC' },
      { icon: 'admin_panel_settings', labelKey: 'LANDING.MENU_ADMIN', descKey: 'LANDING.MENU_ADMIN_DESC' },
    ],
  },
];

/** A captioned real screenshot for the product tour gallery. */
export interface LandingGalleryShot {
  id: string;
  imageUrl: string;
  color: LandingAccent;
  icon: string;
  titleKey: string;
  captionKey: string;
}

/**
 * Real product screenshots (docs/product-hub/screenshots) shown in the
 * "Platform tour" gallery so prospects see the actual UI, not mockups.
 */
export const LANDING_GALLERY: LandingGalleryShot[] = [
  {
    id: 'dashboard',
    imageUrl: '/assets/landing/dashboard.png',
    color: 'cyan',
    icon: 'dashboard',
    titleKey: 'LANDING.GAL_DASHBOARD_TITLE',
    captionKey: 'LANDING.GAL_DASHBOARD_CAP',
  },
  {
    id: 'analytics',
    imageUrl: '/assets/landing/analytics.png',
    color: 'green',
    icon: 'query_stats',
    titleKey: 'LANDING.GAL_ANALYTICS_TITLE',
    captionKey: 'LANDING.GAL_ANALYTICS_CAP',
  },
  {
    id: 'events',
    imageUrl: '/assets/landing/events.png',
    color: 'amber',
    icon: 'notifications_active',
    titleKey: 'LANDING.GAL_EVENTS_TITLE',
    captionKey: 'LANDING.GAL_EVENTS_CAP',
  },
  {
    id: 'studio',
    imageUrl: '/assets/landing/ai-studio.png',
    color: 'purple',
    icon: 'model_training',
    titleKey: 'LANDING.GAL_STUDIO_TITLE',
    captionKey: 'LANDING.GAL_STUDIO_CAP',
  },
  {
    id: 'pipelines',
    imageUrl: '/assets/landing/pipelines.png',
    color: 'cyan',
    icon: 'account_tree',
    titleKey: 'LANDING.GAL_PIPELINES_TITLE',
    captionKey: 'LANDING.GAL_PIPELINES_CAP',
  },
  {
    id: 'superadmin',
    imageUrl: '/assets/landing/superadmin-companies.png',
    color: 'purple',
    icon: 'apartment',
    titleKey: 'LANDING.GAL_SUPERADMIN_TITLE',
    captionKey: 'LANDING.GAL_SUPERADMIN_CAP',
  },
];

export function landingAccentColor(color: LandingAccent): string {
  const map: Record<LandingAccent, string> = {
    cyan: 'var(--accent-cyan)',
    purple: 'var(--accent-purple)',
    green: 'var(--accent-green)',
    amber: '#f59e0b',
  };
  return map[color];
}
