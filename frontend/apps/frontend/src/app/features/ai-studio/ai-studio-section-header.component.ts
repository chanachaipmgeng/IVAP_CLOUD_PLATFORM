import { Component, input } from '@angular/core';
import { TranslateModule } from '@ngx-translate/core';

@Component({
  selector: 'app-ai-studio-section-header',
  standalone: true,
  imports: [TranslateModule],
  template: `
    <div class="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between mb-4">
      <div class="min-w-0 flex-1">
        <div class="flex items-center gap-2 flex-wrap">
          <h2 class="text-lg font-semibold m-0" style="color: var(--mat-sys-on-surface);">
            {{ titleKey() | translate }}
          </h2>
          <ng-content select="[titleExtra]" />
        </div>
        @if (subtitleKey()) {
          <p class="text-sm m-0 mt-1 max-w-2xl" style="color: var(--mat-sys-on-surface-variant);">
            {{ subtitleKey()! | translate }}
          </p>
        }
      </div>
      <div class="flex flex-col sm:flex-row gap-2 shrink-0 w-full sm:w-auto">
        <ng-content select="[actions]" />
      </div>
    </div>
  `,
})
export class AiStudioSectionHeaderComponent {
  titleKey = input.required<string>();
  subtitleKey = input<string | null>(null);
}
