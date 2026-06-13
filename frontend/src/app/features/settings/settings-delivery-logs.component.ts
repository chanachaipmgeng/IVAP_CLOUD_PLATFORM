import { Component } from '@angular/core';
import { NotificationLogsPanelComponent } from './notification-logs-panel.component';
import { SettingsSectionHeaderComponent } from './settings-section-header.component';

@Component({
  selector: 'app-settings-delivery-logs',
  standalone: true,
  host: {
    class: 'ivap-m3-native block',
  },
  imports: [SettingsSectionHeaderComponent, NotificationLogsPanelComponent],
  template: `
    <app-settings-section-header titleKey="SETTINGS.DELIVERY_LOGS_TAB" />
    <div class="rounded-xl ivap-panel p-6 sm:p-8">
      <app-notification-logs-panel />
    </div>
  `,
})
export class SettingsDeliveryLogsComponent {}
