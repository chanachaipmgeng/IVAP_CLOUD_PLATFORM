import { Component, Input } from '@angular/core';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';

@Component({
  selector: 'app-loading-state',
  standalone: true,
  imports: [MatProgressSpinnerModule],
  template: `
    <div class="flex flex-col items-center justify-center py-16 gap-4">
      <mat-spinner [diameter]="diameter" [color]="'primary'"></mat-spinner>
      @if (message) {
        <p class="text-sm text-gray-400">{{ message }}</p>
      }
    </div>
  `,
})
export class LoadingStateComponent {
  @Input() message = 'กำลังโหลดข้อมูล...';
  @Input() diameter = 40;
}
