import { Component, computed, inject } from '@angular/core';
import { RouterLink, RouterLinkActive } from '@angular/router';
import { MatIconModule } from '@angular/material/icon';
import { TranslateModule } from '@ngx-translate/core';
import { SettingsPageService } from './settings-page.service';

export interface SettingsNavItem {
  segment: string;
  icon: string;
  labelKey: string;
}

@Component({
  selector: 'app-settings-nav',
  standalone: true,
  imports: [RouterLink, RouterLinkActive, MatIconModule, TranslateModule],
  templateUrl: './settings-nav.component.html',
})
export class SettingsNavComponent {
  private readonly page = inject(SettingsPageService);

  readonly items = computed(() => {
    const list: SettingsNavItem[] = [
      { segment: 'notifications', icon: 'notifications', labelKey: 'SETTINGS.NOTIFICATIONS' },
      { segment: 'ai', icon: 'tune', labelKey: 'SETTINGS.AI_THRESHOLDS' },
    ];
    if (this.page.canManageApiKeys()) {
      list.push(
        { segment: 'security', icon: 'shield', labelKey: 'SETTINGS.SECURITY_TAB' },
        { segment: 'retention', icon: 'schedule', labelKey: 'SETTINGS.RETENTION_TAB' },
        { segment: 'api-keys', icon: 'vpn_key', labelKey: 'SETTINGS.API_KEYS_TAB' },
      );
    }
    if (this.page.canWorkerReload()) {
      list.push({ segment: 'worker', icon: 'memory', labelKey: 'SETTINGS.WORKER_INFERENCE_TAB' });
    }
    if (this.page.canManageEnterprise()) {
      list.push(
        { segment: 'enterprise', icon: 'corporate_fare', labelKey: 'ENTERPRISE.SETTINGS_TAB' },
        { segment: 'data-exports', icon: 'download', labelKey: 'SETTINGS.DATA_EXPORTS_TAB' },
        { segment: 'delivery-logs', icon: 'receipt_long', labelKey: 'SETTINGS.DELIVERY_LOGS_TAB' },
      );
    }
    if (this.page.canShowDataIntegration()) {
      list.push({ segment: 'integration', icon: 'alt_route', labelKey: 'SETTINGS.INTEGRATION_TAB' });
    }
    return list;
  });
}
