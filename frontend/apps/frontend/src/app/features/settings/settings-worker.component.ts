import { Component } from '@angular/core';
import { TranslateModule } from '@ngx-translate/core';
import { WorkerModelReloadPanelComponent } from '@app/shared/components/worker-model-reload-panel/worker-model-reload-panel.component';
import { SettingsSectionHeaderComponent } from '@app/shared/components/settings-section-header/settings-section-header.component';

@Component({
  selector: 'app-settings-worker',
  standalone: true,
  host: {
    class: 'ivap-m3-native block',
  },
  imports: [TranslateModule, SettingsSectionHeaderComponent, WorkerModelReloadPanelComponent],
  template: `
    <app-settings-section-header titleKey="SETTINGS.WORKER_INFERENCE_TAB" />
    <div class="ivap-panel ivap-panel-body">
      <app-worker-model-reload-panel />
    </div>
  `,
})
export class SettingsWorkerComponent {}
