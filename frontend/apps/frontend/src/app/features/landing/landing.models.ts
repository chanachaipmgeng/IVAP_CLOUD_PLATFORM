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
    id: 'cameras',
    icon: 'videocam',
    color: 'amber',
    titleKey: 'LANDING.FEATURE_CAMERAS_TITLE',
    subKey: 'LANDING.FEATURE_CAMERAS_SUB',
    mockLabelKey: 'LANDING.MOCK_CAMERAS',
    imageUrl: '/assets/landing/cameras-list.png',
  },
  {
    id: 'pipeline',
    icon: 'account_tree',
    color: 'cyan',
    titleKey: 'LANDING.FEATURE_PIPELINE_TITLE',
    subKey: 'LANDING.FEATURE_PIPELINE_SUB',
    mockLabelKey: 'LANDING.MOCK_PIPELINES',
    imageUrl: '/assets/landing/pipelines.png',
  },
  {
    id: 'events',
    icon: 'notifications_active',
    color: 'green',
    titleKey: 'LANDING.FEATURE_EVENT_TITLE',
    subKey: 'LANDING.FEATURE_EVENT_SUB',
    mockLabelKey: 'LANDING.MOCK_EVENTS',
    imageUrl: '/assets/landing/events.png',
  },
  {
    id: 'command-center',
    icon: 'map',
    color: 'cyan',
    titleKey: 'LANDING.FEATURE_LIVE_TITLE',
    subKey: 'LANDING.FEATURE_LIVE_SUB',
    mockLabelKey: 'LANDING.MOCK_LIVE',
    imageUrl: '/assets/landing/command-center.png',
  },
  {
    id: 'studio',
    icon: 'model_training',
    color: 'purple',
    titleKey: 'LANDING.FEATURE_STUDIO_TITLE',
    subKey: 'LANDING.FEATURE_STUDIO_SUB',
    mockLabelKey: 'LANDING.MOCK_STUDIO',
    imageUrl: '/assets/landing/ai-studio-training.png',
  },
  {
    id: 'enterprise',
    icon: 'manage_accounts',
    color: 'purple',
    titleKey: 'LANDING.FEATURE_ENTERPRISE_TITLE',
    subKey: 'LANDING.FEATURE_ENTERPRISE_SUB',
    mockLabelKey: 'LANDING.MOCK_ENTERPRISE',
    imageUrl: '/assets/landing/users.png',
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
    id: 'face',
    icon: 'face',
    color: 'green',
    titleKey: 'LANDING.FEATURE_FACE_TITLE',
    subKey: 'LANDING.FEATURE_FACE_SUB',
    mockLabelKey: 'LANDING.MOCK_FACE',
    imageUrl: '/assets/landing/face-monitor.png',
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
    id: 'integration',
    icon: 'webhook',
    color: 'purple',
    titleKey: 'LANDING.FEATURE_INTEGRATION_TITLE',
    subKey: 'LANDING.FEATURE_INTEGRATION_SUB',
    mockLabelKey: 'LANDING.MOCK_INTEGRATION',
    imageUrl: '/assets/landing/settings-integration.png',
  },
  {
    id: 'playback',
    icon: 'replay',
    color: 'amber',
    titleKey: 'LANDING.FEATURE_PLAYBACK_TITLE',
    subKey: 'LANDING.FEATURE_PLAYBACK_SUB',
    mockLabelKey: 'LANDING.MOCK_PLAYBACK',
    imageUrl: '/assets/landing/playback.png',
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
    icon: 'hub',
    color: 'cyan',
    titleKey: 'LANDING.MENU_LIVE_TITLE',
    items: [
      { icon: 'map', labelKey: 'LANDING.MENU_LIVE_OVERVIEW', descKey: 'LANDING.MENU_LIVE_OVERVIEW_DESC' },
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
      { icon: 'warning_amber', labelKey: 'LANDING.MENU_DRIFT', descKey: 'LANDING.MENU_DRIFT_DESC' },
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
    id: 'command-center',
    imageUrl: '/assets/landing/command-center.png',
    color: 'cyan',
    icon: 'map',
    titleKey: 'LANDING.GAL_COMMAND_CENTER_TITLE',
    captionKey: 'LANDING.GAL_COMMAND_CENTER_CAP',
  },
  {
    id: 'live-wall',
    imageUrl: '/assets/landing/live-wall.png',
    color: 'cyan',
    icon: 'grid_view',
    titleKey: 'LANDING.GAL_WALL_TITLE',
    captionKey: 'LANDING.GAL_WALL_CAP',
  },
  {
    id: 'dashboard',
    imageUrl: '/assets/landing/dashboard.png',
    color: 'amber',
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
    imageUrl: '/assets/landing/ai-studio-training.png',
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
    id: 'enterprise',
    imageUrl: '/assets/landing/users.png',
    color: 'purple',
    icon: 'manage_accounts',
    titleKey: 'LANDING.GAL_ENTERPRISE_TITLE',
    captionKey: 'LANDING.GAL_ENTERPRISE_CAP',
  },
  {
    id: 'face',
    imageUrl: '/assets/landing/face-monitor.png',
    color: 'green',
    icon: 'face',
    titleKey: 'LANDING.GAL_FACE_TITLE',
    captionKey: 'LANDING.GAL_FACE_CAP',
  },
  {
    id: 'integration',
    imageUrl: '/assets/landing/settings-integration.png',
    color: 'purple',
    icon: 'webhook',
    titleKey: 'LANDING.GAL_INTEGRATION_TITLE',
    captionKey: 'LANDING.GAL_INTEGRATION_CAP',
  },
  {
    id: 'playback',
    imageUrl: '/assets/landing/playback.png',
    color: 'amber',
    icon: 'replay',
    titleKey: 'LANDING.GAL_PLAYBACK_TITLE',
    captionKey: 'LANDING.GAL_PLAYBACK_CAP',
  },
];

/** A concrete, vertical-specific deployment example. */
export interface LandingUseCase {
  id: string;
  icon: string;
  color: LandingAccent;
  sectorKey: string;
  titleKey: string;
  descKey: string;
  modelKey: string;
  metricValue: string;
  metricKey: string;
}

/**
 * Concrete customer scenarios — each maps to a different AI model the tenant
 * can train and run on the platform.
 */
export const LANDING_USECASES: LandingUseCase[] = [
  {
    id: 'attendance',
    icon: 'badge',
    color: 'green',
    sectorKey: 'LANDING.UC_ATT_SECTOR',
    titleKey: 'LANDING.UC_ATT_TITLE',
    descKey: 'LANDING.UC_ATT_DESC',
    modelKey: 'LANDING.UC_ATT_MODEL',
    metricValue: '< 1s',
    metricKey: 'LANDING.UC_ATT_METRIC',
  },
  {
    id: 'lpr',
    icon: 'directions_car',
    color: 'cyan',
    sectorKey: 'LANDING.UC_LPR_SECTOR',
    titleKey: 'LANDING.UC_LPR_TITLE',
    descKey: 'LANDING.UC_LPR_DESC',
    modelKey: 'LANDING.UC_LPR_MODEL',
    metricValue: '24/7',
    metricKey: 'LANDING.UC_LPR_METRIC',
  },
  {
    id: 'conveyor',
    icon: 'inventory_2',
    color: 'amber',
    sectorKey: 'LANDING.UC_BOX_SECTOR',
    titleKey: 'LANDING.UC_BOX_TITLE',
    descKey: 'LANDING.UC_BOX_DESC',
    modelKey: 'LANDING.UC_BOX_MODEL',
    metricValue: 'real-time',
    metricKey: 'LANDING.UC_BOX_METRIC',
  },
  {
    id: 'ppe',
    icon: 'health_and_safety',
    color: 'green',
    sectorKey: 'LANDING.UC_PPE_SECTOR',
    titleKey: 'LANDING.UC_PPE_TITLE',
    descKey: 'LANDING.UC_PPE_DESC',
    modelKey: 'LANDING.UC_PPE_MODEL',
    metricValue: 'instant',
    metricKey: 'LANDING.UC_PPE_METRIC',
  },
  {
    id: 'people',
    icon: 'groups',
    color: 'cyan',
    sectorKey: 'LANDING.UC_PEOPLE_SECTOR',
    titleKey: 'LANDING.UC_PEOPLE_TITLE',
    descKey: 'LANDING.UC_PEOPLE_DESC',
    modelKey: 'LANDING.UC_PEOPLE_MODEL',
    metricValue: 'live',
    metricKey: 'LANDING.UC_PEOPLE_METRIC',
  },
  {
    id: 'fall',
    icon: 'personal_injury',
    color: 'purple',
    sectorKey: 'LANDING.UC_FALL_SECTOR',
    titleKey: 'LANDING.UC_FALL_TITLE',
    descKey: 'LANDING.UC_FALL_DESC',
    modelKey: 'LANDING.UC_FALL_MODEL',
    metricValue: '< 2s',
    metricKey: 'LANDING.UC_FALL_METRIC',
  },
];

/** One stage of the train → test → deploy lifecycle, backed by a real screen. */
export interface LandingMlStep {
  step: number;
  icon: string;
  color: LandingAccent;
  titleKey: string;
  descKey: string;
  imageUrl: string;
}

/**
 * The full custom-model lifecycle, each step backed by a real product screen
 * so prospects see that train + test tooling actually ships.
 */
export const LANDING_ML_STEPS: LandingMlStep[] = [
  {
    step: 1,
    icon: 'dataset',
    color: 'cyan',
    titleKey: 'LANDING.ML_DATA_TITLE',
    descKey: 'LANDING.ML_DATA_DESC',
    imageUrl: '/assets/landing/ai-studio-datasets.png',
  },
  {
    step: 2,
    icon: 'fitness_center',
    color: 'purple',
    titleKey: 'LANDING.ML_TRAIN_TITLE',
    descKey: 'LANDING.ML_TRAIN_DESC',
    imageUrl: '/assets/landing/ai-studio-training.png',
  },
  {
    step: 3,
    icon: 'science',
    color: 'green',
    titleKey: 'LANDING.ML_TEST_TITLE',
    descKey: 'LANDING.ML_TEST_DESC',
    imageUrl: '/assets/landing/ai-studio-playground.png',
  },
  {
    step: 4,
    icon: 'rocket_launch',
    color: 'amber',
    titleKey: 'LANDING.ML_DEPLOY_TITLE',
    descKey: 'LANDING.ML_DEPLOY_DESC',
    imageUrl: '/assets/landing/pipelines.png',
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

export interface LandingTestimonial {
  id: string;
  nameKey: string;
  roleKey: string;
  companyKey: string;
  industryIcon: string;
  quoteKey: string;
  color: LandingAccent;
}

export interface LandingPricingTier {
  id: 'starter' | 'business' | 'enterprise';
  nameKey: string;
  priceKey: string;
  subKey: string;
  features: string[];
  ctaKey: string;
  highlighted: boolean;
}

export interface LandingFaqItem {
  questionKey: string;
  answerKey: string;
}

export const LANDING_TESTIMONIALS: LandingTestimonial[] = [
  {
    id: 't1',
    nameKey: 'LANDING.T1_NAME',
    roleKey: 'LANDING.T1_ROLE',
    companyKey: 'LANDING.T1_COMPANY',
    industryIcon: 'precision_manufacturing',
    quoteKey: 'LANDING.T1_QUOTE',
    color: 'amber',
  },
  {
    id: 't2',
    nameKey: 'LANDING.T2_NAME',
    roleKey: 'LANDING.T2_ROLE',
    companyKey: 'LANDING.T2_COMPANY',
    industryIcon: 'local_shipping',
    quoteKey: 'LANDING.T2_QUOTE',
    color: 'cyan',
  },
  {
    id: 't3',
    nameKey: 'LANDING.T3_NAME',
    roleKey: 'LANDING.T3_ROLE',
    companyKey: 'LANDING.T3_COMPANY',
    industryIcon: 'storefront',
    quoteKey: 'LANDING.T3_QUOTE',
    color: 'purple',
  },
];

export const LANDING_PRICING_TIERS: LandingPricingTier[] = [
  {
    id: 'starter',
    nameKey: 'LANDING.PRICING_STARTER_NAME',
    priceKey: 'LANDING.PRICING_STARTER_PRICE',
    subKey: 'LANDING.PRICING_STARTER_SUB',
    features: [
      'LANDING.PRICING_STARTER_F1',
      'LANDING.PRICING_STARTER_F2',
      'LANDING.PRICING_STARTER_F3',
      'LANDING.PRICING_STARTER_F4',
      'LANDING.PRICING_STARTER_F5',
    ],
    ctaKey: 'LANDING.PRICING_START_FREE',
    highlighted: false,
  },
  {
    id: 'business',
    nameKey: 'LANDING.PRICING_BUSINESS_NAME',
    priceKey: 'LANDING.PRICING_BUSINESS_PRICE',
    subKey: 'LANDING.PRICING_BUSINESS_SUB',
    features: [
      'LANDING.PRICING_BUSINESS_F1',
      'LANDING.PRICING_BUSINESS_F2',
      'LANDING.PRICING_BUSINESS_F3',
      'LANDING.PRICING_BUSINESS_F4',
      'LANDING.PRICING_BUSINESS_F5',
      'LANDING.PRICING_BUSINESS_F6',
    ],
    ctaKey: 'LANDING.PRICING_GET_STARTED',
    highlighted: true,
  },
  {
    id: 'enterprise',
    nameKey: 'LANDING.PRICING_ENTERPRISE_NAME',
    priceKey: 'LANDING.PRICING_ENTERPRISE_PRICE',
    subKey: 'LANDING.PRICING_ENTERPRISE_SUB',
    features: [
      'LANDING.PRICING_ENTERPRISE_F1',
      'LANDING.PRICING_ENTERPRISE_F2',
      'LANDING.PRICING_ENTERPRISE_F3',
      'LANDING.PRICING_ENTERPRISE_F4',
      'LANDING.PRICING_ENTERPRISE_F5',
      'LANDING.PRICING_ENTERPRISE_F6',
    ],
    ctaKey: 'LANDING.PRICING_CONTACT_US',
    highlighted: false,
  },
];

export const LANDING_FAQ_ITEMS: LandingFaqItem[] = [
  { questionKey: 'LANDING.FAQ_Q1', answerKey: 'LANDING.FAQ_A1' },
  { questionKey: 'LANDING.FAQ_Q2', answerKey: 'LANDING.FAQ_A2' },
  { questionKey: 'LANDING.FAQ_Q3', answerKey: 'LANDING.FAQ_A3' },
  { questionKey: 'LANDING.FAQ_Q4', answerKey: 'LANDING.FAQ_A4' },
  { questionKey: 'LANDING.FAQ_Q5', answerKey: 'LANDING.FAQ_A5' },
  { questionKey: 'LANDING.FAQ_Q6', answerKey: 'LANDING.FAQ_A6' },
];
