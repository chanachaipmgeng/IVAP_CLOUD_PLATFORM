import { Component, input } from '@angular/core';
import { CommonModule } from '@angular/common';
import { MatIconModule } from '@angular/material/icon';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { MatTooltipModule } from '@angular/material/tooltip';

export type PingStatus = 'pinging' | 'online' | 'offline' | 'unknown';

@Component({
  selector: 'app-ping-indicator',
  standalone: true,
  imports: [CommonModule, MatIconModule, MatProgressSpinnerModule, MatTooltipModule],
  template: `
    <ng-container [ngSwitch]="status()">
      <!-- Pinging -->
      <div *ngSwitchCase="'pinging'" class="flex items-center gap-1 text-[10px]" style="color: var(--text-muted);">
        <mat-spinner diameter="10"></mat-spinner>
        <span>pinging...</span>
      </div>

      <!-- Online -->
      <span *ngSwitchCase="'online'" 
            class="text-[10px] flex items-center gap-1" 
            style="color: var(--accent-green);"
            [matTooltip]="'TCP connected — ' + (latencyMs() ?? '?') + ' ms'">
        <mat-icon class="!text-[12px] !w-3 !h-3">wifi</mat-icon>
        {{ text() || (latencyMs() != null ? latencyMs() + ' ms' : 'reachable') }}
      </span>

      <!-- Offline -->
      <span *ngSwitchCase="'offline'" 
            class="text-[10px] flex items-center gap-1" 
            style="color: var(--accent-red);">
        <mat-icon class="!text-[12px] !w-3 !h-3">wifi_off</mat-icon>
        {{ text() || 'unreachable' }}
      </span>

      <!-- Unknown / default -->
      <span *ngSwitchDefault 
            class="text-[10px] flex items-center gap-1" 
            style="color: var(--text-muted);">
        <mat-icon class="!text-[12px] !w-3 !h-3">help_outline</mat-icon>
        {{ text() || 'unknown' }}
      </span>
    </ng-container>
  `,
})
export class PingIndicatorComponent {
  readonly status = input<PingStatus>('unknown');
  readonly latencyMs = input<number | null | undefined>(null);
  readonly text = input('');
}
