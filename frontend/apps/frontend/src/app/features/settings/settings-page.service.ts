import { Injectable, inject, signal } from '@angular/core';
import { FormBuilder } from '@angular/forms';
import { finalize } from 'rxjs';
import { MatDialog } from '@angular/material/dialog';
import { ToastrService } from 'ngx-toastr';
import { TranslateService } from '@ngx-translate/core';
import { APP_M3_DIALOG_DEFAULTS } from '@app/core/dialog/app-dialog-defaults';
import { SettingService } from '@app/core/services/setting.service';
import { SystemFeaturesService } from '@app/core/services/system-features.service';
import { SessionPolicyService } from '@app/core/services/session-policy.service';
import { RbacService } from '@app/core/services/rbac.service';
import { ApiKeyService, ApiKeyRow } from '@app/core/services/api-key.service';
import {
  CompanySettingResponse,
  NotificationTestChannel,
  RetentionPolicyUpdate,
} from '@app/core/models';
// ApiKeyCreatedDialogComponent dynamically imported where the key is created.
import { ConfirmDialogComponent } from '@app/shared/components/confirm-dialog/confirm-dialog.component';

export type SettingsSectionId =
  | 'company'
  | 'notifications'
  | 'ai'
  | 'security'
  | 'worker'
  | 'enterprise'
  | 'api-keys'
  | 'data-exports'
  | 'delivery-logs'
  | 'integration';

@Injectable({ providedIn: 'root' })
export class SettingsPageService {
  private fb = inject(FormBuilder);
  private settingService = inject(SettingService);
  private systemFeatures = inject(SystemFeaturesService);
  private sessionPolicy = inject(SessionPolicyService);
  private rbac = inject(RbacService);
  private apiKeyService = inject(ApiKeyService);
  private dialog = inject(MatDialog);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);

  private initialized = false;

  settings = signal<CompanySettingResponse | null>(null);
  settingsLoading = signal(false);
  canManageApiKeys = signal(false);
  canWorkerReload = signal(false);
  canManageEnterprise = signal(false);
  canShowDataIntegration = signal(false);
  testNotifying = signal<NotificationTestChannel | null>(null);

  apiKeys = signal<ApiKeyRow[]>([]);
  apiKeysLoading = signal(false);
  apiKeyColumns = ['name', 'prefix', 'scopes', 'last_used_at', 'created_at', 'actions'];

  notificationForm = this.fb.group({
    line_notify_token: [''],
    webhook_url: [''],
    notification_enabled: [false],
    email_alerts_enabled: [false],
    email_recipients: [''],
    telegram_bot_token: [''],
    telegram_chat_id: [''],
    discord_webhook_url: [''],
  });

  aiConfigForm = this.fb.group({
    confidence_threshold: [0.5],
    nms_threshold: [0.4],
    face_threshold: [0.55],
  });

  sessionForm = this.fb.group({
    idle_timeout_minutes: [15],
    idle_warning_lead_minutes: [1],
  });

  // Empty (null) = leave that kind on the global default retention.
  retentionForm = this.fb.group({
    events_days: [null as number | null],
    recordings_days: [null as number | null],
    clips_days: [null as number | null],
    snapshots_days: [null as number | null],
    playground_days: [null as number | null],
    exports_days: [null as number | null],
    camera_streams_days: [null as number | null],
    floor_plans_days: [null as number | null],
  });

  platformAccessTokenMinutes = signal(30);
  refreshTokenEnabled = signal(true);

  newKeyForm = this.fb.group({
    name: [''],
    scopesText: [''],
  });

  ensureInitialized(): void {
    if (this.initialized) return;
    this.initialized = true;
    this.bootstrap();
  }

  private bootstrap(): void {
    this.systemFeatures.ensureLoaded();
    this.systemFeatures.refresh().subscribe((feat) => {
      this.platformAccessTokenMinutes.set(feat.access_token_expire_minutes ?? 30);
      this.refreshTokenEnabled.set(feat.refresh_token_enabled ?? true);
      if (!this.settings()?.session_policy) {
        this.sessionForm.patchValue({
          idle_timeout_minutes: feat.default_session_idle_timeout_minutes ?? 15,
          idle_warning_lead_minutes: feat.default_session_idle_warning_lead_minutes ?? 1,
        });
      }
    });

    const syncIntegrationAccess = (): void => {
      const flagOn = this.systemFeatures.dataIntegration();
      const canWrite =
        this.rbac.hasPermission('integrations:write') ||
        this.rbac.hasPermission('settings:write');
      this.canShowDataIntegration.set(flagOn && canWrite);
    };

    this.rbac.ensureLoaded().subscribe(() => {
      const canSettings = this.rbac.hasPermission('settings:write');
      this.canManageApiKeys.set(canSettings);
      this.canWorkerReload.set(this.rbac.hasPermission('models:write'));
      this.canManageEnterprise.set(canSettings);
      syncIntegrationAccess();
      if (canSettings) {
        this.loadApiKeys();
      }
    });

    this.systemFeatures.refresh().subscribe(() => syncIntegrationAccess());

    this.settingsLoading.set(true);
    this.settingService.get().subscribe({
      next: (data) => {
        this.settings.set(data);
        const emailCh = (data.notification_channels?.['email'] ?? {}) as Record<string, unknown>;
        const rawRcp = emailCh['recipients'];
        const rcpStr = Array.isArray(rawRcp)
          ? (rawRcp as string[]).map((s) => String(s).trim()).filter(Boolean).join(', ')
          : String(rawRcp ?? '').trim();
        const tgCh = (data.notification_channels?.['telegram'] ?? {}) as Record<string, unknown>;
        const discordWebhook = String((data.notification_channels?.['discord_webhook_url'] as string) ?? '');
        this.notificationForm.patchValue({
          line_notify_token: data.line_notify_token ?? '',
          webhook_url: data.webhook_url ?? '',
          notification_enabled: data.notification_enabled,
          email_alerts_enabled: !!emailCh['enabled'],
          email_recipients: rcpStr,
          telegram_bot_token: String(tgCh['bot_token'] ?? ''),
          telegram_chat_id: String(tgCh['chat_id'] ?? ''),
          discord_webhook_url: discordWebhook,
        });
        if (data.ai_default_config) {
          this.aiConfigForm.patchValue(data.ai_default_config as Record<string, number>);
        }
        const sess = (data.session_policy ?? {}) as Record<string, unknown>;
        if (sess['idle_timeout_minutes'] != null || sess['idle_warning_lead_minutes'] != null) {
          this.sessionForm.patchValue({
            idle_timeout_minutes: Number(sess['idle_timeout_minutes'] ?? 15),
            idle_warning_lead_minutes: Number(sess['idle_warning_lead_minutes'] ?? 1),
          });
        }
        const ret = (data.retention_policy ?? {}) as Record<string, unknown>;
        const retNum = (k: string): number | null => (ret[k] == null ? null : Number(ret[k]));
        this.retentionForm.patchValue({
          events_days: retNum('events_days'),
          recordings_days: retNum('recordings_days'),
          clips_days: retNum('clips_days'),
          snapshots_days: retNum('snapshots_days'),
          playground_days: retNum('playground_days'),
          exports_days: retNum('exports_days'),
          camera_streams_days: retNum('camera_streams_days'),
          floor_plans_days: retNum('floor_plans_days'),
        });
        this.settingsLoading.set(false);
      },
      error: () => {
        this.settingsLoading.set(false);
      },
    });
  }

  loadApiKeys(): void {
    if (!this.canManageApiKeys()) return;
    this.apiKeysLoading.set(true);
    this.apiKeyService.list().subscribe({
      next: (res) => {
        this.apiKeys.set(res.items);
        this.apiKeysLoading.set(false);
      },
      error: (err) => {
        this.toastr.error(
          err.error?.detail || this.translate.instant('TOAST.API_KEY_CREATE_FAIL'),
          this.translate.instant('TOAST.ERROR'),
        );
        this.apiKeysLoading.set(false);
      },
    });
  }

  createApiKey(): void {
    const name = this.newKeyForm.get('name')?.value?.trim();
    if (!name) {
      this.toastr.warning(
        this.translate.instant('TOAST.API_KEY_NAME_REQUIRED'),
        this.translate.instant('TOAST.API_KEY_TITLE'),
      );
      return;
    }
    const scopesRaw = this.newKeyForm.get('scopesText')?.value?.trim();
    const scopes = scopesRaw
      ? scopesRaw.split(/[\s,]+/).map((s) => s.trim()).filter(Boolean)
      : undefined;
    this.apiKeyService.create(name, scopes).subscribe({
      next: async (created) => {
        this.newKeyForm.patchValue({ name: '', scopesText: '' });
        this.loadApiKeys();
        const { ApiKeyCreatedDialogComponent } = await import('./api-key-created-dialog.component');
        this.dialog.open(ApiKeyCreatedDialogComponent, {
          ...APP_M3_DIALOG_DEFAULTS,
          disableClose: true,
          data: created,
        });
      },
      error: (err) =>
        this.toastr.error(
          err.error?.detail || this.translate.instant('TOAST.API_KEY_CREATE_FAIL'),
          this.translate.instant('TOAST.ERROR'),
        ),
    });
  }

  revokeApiKey(row: ApiKeyRow): void {
    this.dialog
      .open(ConfirmDialogComponent, {
        ...APP_M3_DIALOG_DEFAULTS,
        data: {
          title: this.translate.instant('TOAST.API_KEY_REVOKE_CONFIRM_TITLE'),
          message: this.translate.instant('TOAST.API_KEY_REVOKE_CONFIRM_MSG', { name: row.name }),
          confirmText: this.translate.instant('TOAST.API_KEY_REVOKE_BTN'),
          color: 'warn',
          icon: 'warning',
        },
      })
      .afterClosed()
      .subscribe((ok) => {
        if (!ok) return;
        this.apiKeyService.revoke(row.id).subscribe({
          next: () => {
            this.toastr.success(
              this.translate.instant('TOAST.API_KEY_REVOKED'),
              this.translate.instant('TOAST.API_KEY_TITLE'),
            );
            this.loadApiKeys();
          },
          error: (err) =>
            this.toastr.error(
              err.error?.detail || this.translate.instant('TOAST.API_KEY_REVOKE_FAIL'),
              this.translate.instant('TOAST.ERROR'),
            ),
        });
      });
  }

  rotateApiKey(row: ApiKeyRow): void {
    this.dialog
      .open(ConfirmDialogComponent, {
        ...APP_M3_DIALOG_DEFAULTS,
        data: {
          title: this.translate.instant('TOAST.API_KEY_ROTATE_CONFIRM_TITLE'),
          message: this.translate.instant('TOAST.API_KEY_ROTATE_CONFIRM_MSG', { name: row.name }),
          confirmText: this.translate.instant('TOAST.API_KEY_ROTATE_BTN'),
          color: 'primary',
          icon: 'autorenew',
        },
      })
      .afterClosed()
      .subscribe((ok) => {
        if (!ok) return;
        this.apiKeyService.rotate(row.id).subscribe({
          next: async (created) => {
            this.toastr.success(
              this.translate.instant('TOAST.API_KEY_ROTATED'),
              this.translate.instant('TOAST.API_KEY_TITLE'),
            );
            this.loadApiKeys();
            const { ApiKeyCreatedDialogComponent } = await import('./api-key-created-dialog.component');
            this.dialog.open(ApiKeyCreatedDialogComponent, {
              ...APP_M3_DIALOG_DEFAULTS,
              disableClose: true,
              data: created,
            });
          },
          error: (err) =>
            this.toastr.error(
              err.error?.detail || this.translate.instant('TOAST.API_KEY_ROTATE_FAIL'),
              this.translate.instant('TOAST.ERROR'),
            ),
        });
      });
  }

  saveNotifications(): void {
    const raw = this.notificationForm.getRawValue();
    const telegramBotToken = raw.telegram_bot_token?.trim();
    const telegramChatId = raw.telegram_chat_id?.trim();
    const discordWebhookUrl = raw.discord_webhook_url?.trim();
    const recipients = String(raw.email_recipients ?? '')
      .split(/[,;\s]+/)
      .map((s) => s.trim())
      .filter(Boolean);
    const notification_channels: Record<string, unknown> = {
      email: {
        enabled: !!raw.email_alerts_enabled,
        recipients,
      },
      telegram:
        telegramBotToken || telegramChatId
          ? { bot_token: telegramBotToken ?? '', chat_id: telegramChatId ?? '' }
          : null,
      discord_webhook_url: discordWebhookUrl || null,
    };
    const data = {
      line_notify_token: raw.line_notify_token?.trim() || null,
      webhook_url: raw.webhook_url?.trim() || null,
      notification_enabled: raw.notification_enabled ?? undefined,
      notification_channels,
    };
    this.settingService.updateNotifications(data).subscribe({
      next: (res) => {
        this.settings.set(res);
        this.notificationForm.markAsPristine();
        this.toastr.success(
          this.translate.instant('TOAST.SETTINGS_NOTIF_SAVED'),
          this.translate.instant('TOAST.SETTINGS_TITLE'),
        );
      },
      error: () =>
        this.toastr.error(
          this.translate.instant('TOAST.SETTINGS_NOTIF_FAIL'),
          this.translate.instant('TOAST.ERROR'),
        ),
    });
  }

  saveAIConfig(): void {
    this.settingService
      .updateAIConfig({
        ai_default_config: this.aiConfigForm.getRawValue(),
      })
      .subscribe({
        next: () => {
          this.aiConfigForm.markAsPristine();
          this.toastr.success(
            this.translate.instant('TOAST.SETTINGS_AI_SAVED'),
            this.translate.instant('TOAST.SETTINGS_TITLE'),
          );
        },
        error: () =>
          this.toastr.error(
            this.translate.instant('TOAST.SETTINGS_AI_FAIL'),
            this.translate.instant('TOAST.ERROR'),
          ),
      });
  }

  saveSessionPolicy(): void {
    const raw = this.sessionForm.getRawValue();
    this.settingService
      .updateSessionPolicy({
        idle_timeout_minutes: Number(raw.idle_timeout_minutes),
        idle_warning_lead_minutes: Number(raw.idle_warning_lead_minutes),
      })
      .subscribe({
        next: (res) => {
          this.settings.set(res);
          this.sessionForm.markAsPristine();
          this.sessionPolicy.refresh().subscribe();
          this.toastr.success(
            this.translate.instant('TOAST.SETTINGS_SESSION_SAVED'),
            this.translate.instant('TOAST.SETTINGS_TITLE'),
          );
        },
        error: (err) =>
          this.toastr.error(
            err.error?.detail || this.translate.instant('TOAST.SETTINGS_SESSION_FAIL'),
            this.translate.instant('TOAST.ERROR'),
          ),
      });
  }

  saveRetention(): void {
    const raw = this.retentionForm.getRawValue();
    const data: RetentionPolicyUpdate = {};
    for (const [key, value] of Object.entries(raw)) {
      if (value !== null && value !== undefined && (value as unknown) !== '') {
        (data as Record<string, number>)[key] = Number(value);
      }
    }
    this.settingService.updateRetention(data).subscribe({
      next: (res) => {
        this.settings.set(res);
        this.retentionForm.markAsPristine();
        this.toastr.success(
          this.translate.instant('TOAST.SETTINGS_RETENTION_SAVED'),
          this.translate.instant('TOAST.SETTINGS_TITLE'),
        );
      },
      error: (err) =>
        this.toastr.error(
          err.error?.detail || this.translate.instant('TOAST.SETTINGS_RETENTION_FAIL'),
          this.translate.instant('TOAST.ERROR'),
        ),
    });
  }

  testNotificationChannel(channel: NotificationTestChannel): void {
    if (this.testNotifying()) return;
    this.testNotifying.set(channel);
    this.settingService
      .testNotification({ channel })
      .pipe(finalize(() => this.testNotifying.set(null)))
      .subscribe({
        next: (res) => {
          const title = this.translate.instant('SETTINGS.TEST_NOTIF_TITLE');
          if (res.success) {
            this.toastr.success(
              `${res.channel}: OK (${res.latency_ms.toFixed(0)} ms)`,
              title,
            );
          } else {
            this.toastr.warning(
              `${res.channel}: failed — ${res.detail ?? 'unknown'}`,
              title,
            );
          }
        },
        error: (err) => {
          const d = err.error?.detail;
          this.toastr.error(
            typeof d === 'string' ? d : this.translate.instant('SETTINGS.TEST_NOTIF_FAIL'),
            this.translate.instant('SETTINGS.TEST_NOTIF_TITLE'),
          );
        },
      });
  }

  canDeactivate(): boolean {
    return (
      !this.notificationForm.dirty &&
      !this.aiConfigForm.dirty &&
      !this.sessionForm.dirty &&
      !this.retentionForm.dirty
    );
  }
}
