import { Component, input } from '@angular/core';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { TranslateModule } from '@ngx-translate/core';

@Component({
  selector: 'app-loading-state',
  standalone: true,
  imports: [MatProgressSpinnerModule, TranslateModule],
  template: `
    <div class="flex flex-col items-center justify-center py-16 gap-4">
      <mat-spinner [diameter]="diameter()" [color]="'primary'"></mat-spinner>
      @if (message()) {
        <p class="text-sm text-secondary">{{ message() | translate }}</p>
      }
    </div>
  `,
})
export class LoadingStateComponent {
  readonly message = input('COMMON.LOADING');
  readonly diameter = input(40);
}
