import { Component } from '@angular/core';
import { NotificationLogsPanelComponent } from './notification-logs-panel.component';
import { SettingsSectionHeaderComponent } from '@app/shared/components/settings-section-header/settings-section-header.component';

@Component({
  selector: 'app-settings-delivery-logs',
  standalone: true,
  host: {
    class: 'ivap-m3-native block',
  },
  imports: [SettingsSectionHeaderComponent, NotificationLogsPanelComponent],
  template: `
    <app-settings-section-header titleKey="SETTINGS.DELIVERY_LOGS_TAB" />
    <div class="ivap-panel ivap-panel-body">
      <app-notification-logs-panel />
    </div>
  `,
})
export class SettingsDeliveryLogsComponent {}
