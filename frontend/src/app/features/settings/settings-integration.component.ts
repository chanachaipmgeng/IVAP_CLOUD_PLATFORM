import { Component } from '@angular/core';
import { IntegrationRoutingPanelComponent } from './integration-routing-panel.component';
import { SettingsSectionHeaderComponent } from './settings-section-header.component';

@Component({
  selector: 'app-settings-integration',
  standalone: true,
  host: {
    class: 'ivap-m3-native block',
  },
  imports: [SettingsSectionHeaderComponent, IntegrationRoutingPanelComponent],
  template: `
    <app-settings-section-header titleKey="SETTINGS.INTEGRATION_TAB" />
    <div class="rounded-xl ivap-panel p-6 sm:p-8">
      <app-integration-routing-panel />
    </div>
  `,
})
export class SettingsIntegrationComponent {}
