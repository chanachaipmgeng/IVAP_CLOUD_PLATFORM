export type LandingAccent = 'cyan' | 'purple' | 'green' | 'amber';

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
    imageUrl: '/assets/landing/live-stream.webp',
  },
  {
    id: 'face',
    icon: 'face',
    color: 'green',
    titleKey: 'LANDING.FEATURE_FACE_TITLE',
    subKey: 'LANDING.FEATURE_FACE_SUB',
    mockLabelKey: 'LANDING.MOCK_FACE',
    imageUrl: '/assets/landing/face-monitor.webp',
  },
  {
    id: 'dashboard',
    icon: 'dashboard',
    color: 'amber',
    titleKey: 'LANDING.FEATURE_DASHBOARD_TITLE',
    subKey: 'LANDING.FEATURE_DASHBOARD_SUB',
    mockLabelKey: 'LANDING.MOCK_DASHBOARD',
    imageUrl: '/assets/landing/dashboard.webp',
  },
  {
    id: 'analytics',
    icon: 'grid_on',
    color: 'cyan',
    titleKey: 'LANDING.FEATURE_ANALYTICS_TITLE',
    subKey: 'LANDING.FEATURE_ANALYTICS_SUB',
    mockLabelKey: 'LANDING.MOCK_ANALYTICS',
    imageUrl: '/assets/landing/analytics.webp',
  },
  {
    id: 'studio',
    icon: 'model_training',
    color: 'purple',
    titleKey: 'LANDING.FEATURE_STUDIO_TITLE',
    subKey: 'LANDING.FEATURE_STUDIO_SUB',
    mockLabelKey: 'LANDING.MOCK_STUDIO',
    imageUrl: '/assets/landing/ai-studio.webp',
  },
  {
    id: 'models',
    icon: 'psychology',
    color: 'purple',
    titleKey: 'LANDING.FEATURE_MODELS_TITLE',
    subKey: 'LANDING.FEATURE_MODELS_SUB',
    mockLabelKey: 'LANDING.MOCK_MODELS',
    imageUrl: '/assets/landing/ai-models.webp',
  },
];

export const LANDING_STEPS: LandingStep[] = [
  { titleKey: 'LANDING.STEP_1_TITLE', subKey: 'LANDING.STEP_1_SUB' },
  { titleKey: 'LANDING.STEP_2_TITLE', subKey: 'LANDING.STEP_2_SUB' },
  { titleKey: 'LANDING.STEP_3_TITLE', subKey: 'LANDING.STEP_3_SUB' },
  { titleKey: 'LANDING.STEP_4_TITLE', subKey: 'LANDING.STEP_4_SUB' },
  { titleKey: 'LANDING.STEP_5_TITLE', subKey: 'LANDING.STEP_5_SUB' },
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
