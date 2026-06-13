import { Component } from '@angular/core';
import { TranslateModule } from '@ngx-translate/core';
import { WorkerModelReloadPanelComponent } from '../../shared/components/worker-model-reload-panel/worker-model-reload-panel.component';
import { SettingsSectionHeaderComponent } from './settings-section-header.component';

@Component({
  selector: 'app-settings-worker',
  standalone: true,
  host: {
    class: 'ivap-m3-native block',
  },
  imports: [TranslateModule, SettingsSectionHeaderComponent, WorkerModelReloadPanelComponent],
  template: `
    <app-settings-section-header titleKey="SETTINGS.WORKER_INFERENCE_TAB" />
    <div class="rounded-xl ivap-panel p-6 sm:p-8">
      <app-worker-model-reload-panel surface="m3" />
    </div>
  `,
})
export class SettingsWorkerComponent {}
