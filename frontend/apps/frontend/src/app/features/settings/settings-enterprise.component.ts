import { Component } from '@angular/core';
import { EnterpriseAdminPanelComponent } from './enterprise-admin-panel.component';
import { SettingsSectionHeaderComponent } from './settings-section-header.component';

@Component({
  selector: 'app-settings-enterprise',
  standalone: true,
  host: {
    class: 'ivap-m3-native block',
  },
  imports: [SettingsSectionHeaderComponent, EnterpriseAdminPanelComponent],
  template: `
    <app-settings-section-header titleKey="ENTERPRISE.SETTINGS_TAB" />
    <div class="rounded-xl ivap-panel p-6 sm:p-8">
      <app-enterprise-admin-panel />
    </div>
  `,
})
export class SettingsEnterpriseComponent {}
