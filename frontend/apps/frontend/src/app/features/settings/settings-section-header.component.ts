import { Component, input } from '@angular/core';
import { TranslateModule } from '@ngx-translate/core';

@Component({
  selector: 'app-settings-section-header',
  standalone: true,
  imports: [TranslateModule],
  template: `
    <div class="mb-4">
      <h2 class="text-lg font-semibold m-0" style="color: var(--mat-sys-on-surface);">
        {{ titleKey() | translate }}
      </h2>
      @if (subtitleKey()) {
        <p class="text-sm m-0 mt-1" style="color: var(--mat-sys-on-surface-variant);">
          {{ subtitleKey()! | translate }}
        </p>
      }
    </div>
  `,
})
export class SettingsSectionHeaderComponent {
  titleKey = input.required<string>();
  subtitleKey = input<string | null>(null);
}
