import { Component } from '@angular/core';
import { DataExportsPanelComponent } from './data-exports-panel.component';
import { SettingsSectionHeaderComponent } from '@app/shared/components/settings-section-header/settings-section-header.component';

@Component({
  selector: 'app-settings-data-exports',
  standalone: true,
  host: {
    class: 'ivap-m3-native block',
  },
  imports: [SettingsSectionHeaderComponent, DataExportsPanelComponent],
  template: `
    <app-settings-section-header titleKey="SETTINGS.DATA_EXPORTS_TAB" />
    <div class="ivap-panel ivap-panel-body">
      <app-data-exports-panel />
    </div>
  `,
})
export class SettingsDataExportsComponent {}
