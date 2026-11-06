import { NgClass } from '@angular/common';
import { Component, input, output } from '@angular/core';
import { MatIconModule } from '@angular/material/icon';
import { MatButtonModule } from '@angular/material/button';
import { TranslateModule } from '@ngx-translate/core';

@Component({
  selector: 'app-empty-state',
  standalone: true,
  imports: [NgClass, MatIconModule, MatButtonModule, TranslateModule],
  template: `
    <div
      class="flex flex-col items-center justify-center text-center"
      [ngClass]="compact() ? 'py-6' : 'py-16'"
    >
      <div
        class="icon-tile rounded-2xl mb-3"
        style="background: rgba(6, 182, 212, 0.1);"
        [ngClass]="compact() ? 'icon-tile--lg w-12 h-12' : 'icon-tile--2xl w-16 h-16 mb-4'"
      >
        <mat-icon style="color: var(--accent-cyan);">{{ icon() }}</mat-icon>
      </div>
      <h3
        class="font-semibold text-primary mb-1 m-0"
        [ngClass]="compact() ? 'text-sm' : 'text-lg'"
      >
        {{ title() }}
      </h3>
      @if (subtitle()) {
        <p class="text-muted max-w-sm m-0" [ngClass]="compact() ? 'text-xs leading-relaxed' : 'text-sm'">
          {{ subtitle() }}
        </p>
      }
      <div class="mt-4 flex flex-col items-center gap-3">
        <ng-content></ng-content>
      </div>
    </div>
  `,
})
export class EmptyStateComponent {
  readonly icon = input('inbox');
  readonly title = input('');
  readonly subtitle = input('');
  /** Smaller padding and typography for panels / chart cards. */
  readonly compact = input(false);
  readonly retry = output<void>();
}
