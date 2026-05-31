import { Routes } from '@angular/router';
import { authGuard } from './core/guards/auth.guard';
import { aiStudioFeatureGuard } from './core/guards/ai-studio-feature.guard';
import { superadminGuard } from './core/guards/superadmin.guard';
import { tenantGuard } from './core/guards/tenant.guard';
import { companyAdminGuard } from './core/guards/company-admin.guard';
import { landingRedirectGuard } from './core/guards/landing-redirect.guard';
import { UnsavedChangesGuard } from './core/guards/unsaved-changes.guard';

export const routes: Routes = [
  {
    path: '',
    pathMatch: 'full',
    loadComponent: () =>
      import('./features/landing/landing.component').then((m) => m.LandingComponent),
    canActivate: [landingRedirectGuard],
  },
  {
    path: 'login',
    loadComponent: () =>
      import('./features/auth/login.component').then((m) => m.LoginComponent),
  },
  {
    path: 'auth/sso-complete',
    loadComponent: () =>
      import('./features/auth/sso-complete.component').then((m) => m.SsoCompleteComponent),
  },
  {
    path: 'register',
    loadComponent: () =>
      import('./features/auth/register.component').then((m) => m.RegisterComponent),
  },
  {
    path: 'forgot-password',
    loadComponent: () =>
      import('./features/auth/forgot-password.component').then((m) => m.ForgotPasswordComponent),
  },

  {
    path: 'superadmin',
    loadComponent: () =>
      import('./layouts/superadmin-layout/superadmin-layout.component').then(
        (m) => m.SuperadminLayoutComponent
      ),
    canActivate: [authGuard, superadminGuard],
    children: [
      { path: '', redirectTo: 'companies', pathMatch: 'full' },
      {
        path: 'companies',
        loadComponent: () =>
          import('./features/superadmin/company-management/company-management.component').then(
            (m) => m.CompanyManagementComponent
          ),
      },
      {
        path: 'users',
        loadComponent: () =>
          import('./features/superadmin/platform-users/platform-users.component').then(
            (m) => m.PlatformUsersComponent
          ),
      },
      {
        path: 'models',
        loadComponent: () =>
          import('./features/superadmin/global-models/global-models.component').then(
            (m) => m.GlobalModelsComponent
          ),
      },
      {
        path: 'observability',
        loadComponent: () =>
          import('./features/superadmin/observability/observability.component').then(
            (m) => m.ObservabilityComponent
          ),
      },
      {
        path: 'logs',
        loadComponent: () =>
          import('./features/superadmin/system-logs/system-logs.component').then(
            (m) => m.SystemLogsComponent
          ),
      },
      {
        path: 'audit-logs',
        loadComponent: () =>
          import('./features/superadmin/audit-logs/audit-logs.component').then(
            (m) => m.AuditLogsComponent
          ),
      },
      {
        path: 'feature-flags',
        loadComponent: () =>
          import('./features/superadmin/feature-flags/feature-flags.component').then(
            (m) => m.FeatureFlagsComponent
          ),
      },
      {
        path: 'profile',
        loadComponent: () =>
          import('./features/profile/profile.component').then(
            (m) => m.ProfileComponent
          ),
      },
    ],
  },

  {
    path: 'app',
    loadComponent: () =>
      import('./layouts/tenant-layout/tenant-layout.component').then(
        (m) => m.TenantLayoutComponent
      ),
    canActivate: [authGuard, tenantGuard],
    children: [
      { path: '', redirectTo: 'dashboard', pathMatch: 'full' },
      {
        path: 'dashboard',
        loadComponent: () =>
          import('./features/dashboard/dashboard.component').then(
            (m) => m.DashboardComponent
          ),
      },
      {
        path: 'profile',
        loadComponent: () =>
          import('./features/profile/profile.component').then(
            (m) => m.ProfileComponent
          ),
      },
      {
        path: 'analytics',
        loadComponent: () =>
          import('./features/analytics/analytics.component').then(
            (m) => m.AnalyticsComponent
          ),
      },
      {
        path: 'locations',
        loadComponent: () =>
          import('./features/locations/location-list.component').then(
            (m) => m.LocationListComponent
          ),
      },
      {
        path: 'locations/:locationId/map',
        loadComponent: () =>
          import('./features/locations/emap-location.component').then(
            (m) => m.EmapLocationComponent
          ),
      },
      {
        path: 'playback',
        loadComponent: () =>
          import('./features/playback/playback.component').then(
            (m) => m.PlaybackComponent
          ),
      },
      {
        path: 'video-wall',
        loadComponent: () =>
          import('./features/video-wall/video-wall.component').then(
            (m) => m.VideoWallComponent
          ),
      },
      {
        path: 'cameras/health',
        loadComponent: () =>
          import('./features/cameras/camera-health.component').then(
            (m) => m.CameraHealthComponent
          ),
      },
      {
        path: 'cameras',
        loadComponent: () =>
          import('./features/cameras/camera-list.component').then(
            (m) => m.CameraListComponent
          ),
      },
      {
        path: 'cameras/ingest/:feedId',
        loadComponent: () =>
          import('./features/cameras/browser-camera-ingest.component').then(
            (m) => m.BrowserCameraIngestComponent
          ),
      },
      {
        path: 'pipelines',
        loadComponent: () =>
          import('./features/pipelines/pipeline-list.component').then(
            (m) => m.PipelineListComponent
          ),
      },
      {
        path: 'ai-models',
        canActivate: [companyAdminGuard],
        loadComponent: () =>
          import('./features/ai-models/company-ai-models.component').then(
            (m) => m.CompanyAiModelsComponent,
          ),
      },
      {
        path: 'algorithms',
        loadComponent: () =>
          import('./features/algorithms/algorithm-store.component').then(
            (m) => m.AlgorithmStoreComponent
          ),
      },
      {
        path: 'events',
        loadComponent: () =>
          import('./features/events/event-list.component').then(
            (m) => m.EventListComponent
          ),
      },
      {
        path: 'users',
        loadComponent: () =>
          import('./features/users/user-management/user-management.component').then(
            (m) => m.UserManagementComponent
          ),
      },
      {
        path: 'users/:id/face',
        loadComponent: () =>
          import('./features/users/face-enrollment/face-enrollment.component').then(
            (m) => m.FaceEnrollmentComponent
          ),
      },
      {
        path: 'settings',
        canDeactivate: [UnsavedChangesGuard],
        loadComponent: () =>
          import('./features/settings/settings.component').then(
            (m) => m.SettingsComponent
          ),
      },
      {
        path: 'live',
        loadComponent: () =>
          import('./features/live-hub/live-hub.component').then((m) => m.LiveHubComponent),
      },
      {
        path: 'live/:pipelineId',
        loadComponent: () =>
          import('./features/live-stream/live-stream.component').then(
            (m) => m.LiveStreamComponent
          ),
      },
      {
        path: 'face-monitor',
        loadComponent: () =>
          import('./features/face-monitor/face-monitor.component').then(
            (m) => m.FaceMonitorComponent
          ),
      },
      {
        path: 'ai-studio/drift-alerts',
        canActivate: [aiStudioFeatureGuard],
        loadComponent: () =>
          import('./features/ai-studio/drift-alerts/drift-alerts.component').then(
            (m) => m.DriftAlertsComponent
          ),
      },
      {
        path: 'ai-studio/playground',
        canActivate: [aiStudioFeatureGuard],
        loadComponent: () =>
          import('./features/ai-studio/playground/playground.component').then(
            (m) => m.PlaygroundComponent
          ),
      },
      {
        path: 'ai-studio/datasets',
        canActivate: [aiStudioFeatureGuard],
        loadComponent: () =>
          import('./features/ai-studio/datasets/dataset-list.component').then(
            (m) => m.DatasetListComponent
          ),
      },
      {
        path: 'ai-studio/datasets/:id',
        canActivate: [aiStudioFeatureGuard],
        loadComponent: () =>
          import('./features/ai-studio/datasets/dataset-detail.component').then(
            (m) => m.DatasetDetailComponent
          ),
      },
      {
        path: 'ai-studio/datasets/:id/annotate/:imageIndex',
        canActivate: [aiStudioFeatureGuard],
        loadComponent: () =>
          import('./features/ai-studio/datasets/annotation-editor.component').then(
            (m) => m.AnnotationEditorComponent
          ),
      },
      {
        path: 'ai-studio/training',
        canActivate: [aiStudioFeatureGuard],
        loadComponent: () =>
          import('./features/ai-studio/training/training-list.component').then(
            (m) => m.TrainingListComponent
          ),
      },
      {
        path: 'ai-studio/training/:id',
        canActivate: [aiStudioFeatureGuard],
        loadComponent: () =>
          import('./features/ai-studio/training/training-detail.component').then(
            (m) => m.TrainingDetailComponent
          ),
      },
    ],
  },

  {
    path: 'error/500',
    loadComponent: () =>
      import('./shared/components/error-pages/server-error.component').then(
        (m) => m.ServerErrorComponent
      ),
  },
  {
    path: 'error/403',
    loadComponent: () =>
      import('./shared/components/error-pages/forbidden.component').then(
        (m) => m.ForbiddenComponent
      ),
  },

  {
    path: '**',
    loadComponent: () =>
      import('./shared/components/error-pages/not-found.component').then(
        (m) => m.NotFoundComponent
      ),
  },
];
