import { Component } from '@angular/core';
import { MatIconModule } from '@angular/material/icon';

@Component({
  selector: 'app-system-logs',
  standalone: true,
  imports: [MatIconModule],
  template: `
    <div class="space-y-6">
      <div>
        <h1 class="text-2xl font-bold" style="color: var(--text-primary);">System Logs</h1>
        <p class="text-sm mt-1" style="color: var(--text-muted);">Monitor platform activity and system events</p>
      </div>
      <div class="rounded-xl p-12 cyber-border flex flex-col items-center gap-4" style="background: var(--bg-card);">
        <div class="w-16 h-16 rounded-2xl flex items-center justify-center" style="background: rgba(100, 116, 139, 0.1);">
          <mat-icon style="color: var(--text-muted); font-size: 32px; width: 32px; height: 32px;">receipt_long</mat-icon>
        </div>
        <p class="text-sm" style="color: var(--text-muted);">System log viewer will be available in a future update.</p>
        <span class="text-xs px-3 py-1 rounded-full" style="background: var(--bg-input); color: var(--text-muted); border: 1px solid var(--border-color);">Coming Soon</span>
      </div>
    </div>
  `,
})
export class SystemLogsComponent {}
