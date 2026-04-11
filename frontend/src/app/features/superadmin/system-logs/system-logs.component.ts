import { Component } from '@angular/core';
import { MatCardModule } from '@angular/material/card';
import { MatIconModule } from '@angular/material/icon';

@Component({
  selector: 'app-system-logs',
  standalone: true,
  imports: [MatCardModule, MatIconModule],
  template: `
    <div class="space-y-4">
      <h1 class="text-2xl font-bold text-white">System Logs</h1>
      <mat-card class="!bg-gray-800 !text-gray-300">
        <mat-card-content class="flex items-center gap-3 p-8">
          <mat-icon class="!text-gray-500 !text-5xl !w-12 !h-12">receipt_long</mat-icon>
          <p class="text-gray-400">System log viewer will be implemented here.</p>
        </mat-card-content>
      </mat-card>
    </div>
  `,
})
export class SystemLogsComponent {}
