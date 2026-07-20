import { Component } from '@angular/core';
import { EnterpriseAdminPanelComponent } from './enterprise-admin-panel.component';
import { SettingsSectionHeaderComponent } from '@app/shared/components/settings-section-header/settings-section-header.component';

@Component({
  selector: 'app-settings-enterprise',
  standalone: true,
  host: {
    class: 'ivap-m3-native block',
  },
  imports: [SettingsSectionHeaderComponent, EnterpriseAdminPanelComponent],
  template: `
    <app-settings-section-header titleKey="ENTERPRISE.SETTINGS_TAB" />
    <div class="ivap-panel ivap-panel-body">
      <app-enterprise-admin-panel />
    </div>
  `,
})
export class SettingsEnterpriseComponent {}
