import { Routes } from '@angular/router';
import { UnsavedChangesGuard } from '../../core/guards/unsaved-changes.guard';
import { SettingsLayoutComponent } from './settings-layout.component';
import { settingsIntegrationGuard, settingsPermissionGuard } from './settings.guards';

export const SETTINGS_ROUTES: Routes = [
  {
    path: '',
    component: SettingsLayoutComponent,
    canDeactivate: [UnsavedChangesGuard],
    children: [
      { path: '', redirectTo: 'notifications', pathMatch: 'full' },
      {
        path: 'company',
        loadComponent: () =>
          import('./settings-company.component').then((m) => m.SettingsCompanyComponent),
      },
      {
        path: 'notifications',
        loadComponent: () =>
          import('./settings-notifications.component').then((m) => m.SettingsNotificationsComponent),
      },
      {
        path: 'ai',
        loadComponent: () =>
          import('./settings-ai.component').then((m) => m.SettingsAiComponent),
      },
      {
        path: 'security',
        canActivate: [settingsPermissionGuard('settings:write')],
        loadComponent: () =>
          import('./settings-security.component').then((m) => m.SettingsSecurityComponent),
      },
      {
        path: 'retention',
        canActivate: [settingsPermissionGuard('settings:write')],
        loadComponent: () =>
          import('./settings-retention.component').then((m) => m.SettingsRetentionComponent),
      },
      {
        path: 'worker',
        canActivate: [settingsPermissionGuard('models:write')],
        loadComponent: () =>
          import('./settings-worker.component').then((m) => m.SettingsWorkerComponent),
      },
      {
        path: 'enterprise',
        canActivate: [settingsPermissionGuard('settings:write')],
        loadComponent: () =>
          import('./settings-enterprise.component').then((m) => m.SettingsEnterpriseComponent),
      },
      {
        path: 'api-keys',
        canActivate: [settingsPermissionGuard('settings:write')],
        loadComponent: () =>
          import('./settings-api-keys.component').then((m) => m.SettingsApiKeysComponent),
      },
      {
        path: 'data-exports',
        canActivate: [settingsPermissionGuard('settings:write')],
        loadComponent: () =>
          import('./settings-data-exports.component').then((m) => m.SettingsDataExportsComponent),
      },
      {
        path: 'delivery-logs',
        canActivate: [settingsPermissionGuard('settings:write')],
        loadComponent: () =>
          import('./settings-delivery-logs.component').then((m) => m.SettingsDeliveryLogsComponent),
      },
      {
        path: 'integration',
        canActivate: [settingsIntegrationGuard],
        loadComponent: () =>
          import('./settings-integration.component').then((m) => m.SettingsIntegrationComponent),
      },
    ],
  },
];
