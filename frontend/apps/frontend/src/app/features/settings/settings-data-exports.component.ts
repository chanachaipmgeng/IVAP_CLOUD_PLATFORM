import { Component } from '@angular/core';
import { DataExportsPanelComponent } from './data-exports-panel.component';
import { SettingsSectionHeaderComponent } from './settings-section-header.component';

@Component({
  selector: 'app-settings-data-exports',
  standalone: true,
  host: {
    class: 'ivap-m3-native block',
  },
  imports: [SettingsSectionHeaderComponent, DataExportsPanelComponent],
  template: `
    <app-settings-section-header titleKey="SETTINGS.DATA_EXPORTS_TAB" />
    <div class="rounded-xl ivap-panel p-6 sm:p-8">
      <app-data-exports-panel />
    </div>
  `,
})
export class SettingsDataExportsComponent {}
