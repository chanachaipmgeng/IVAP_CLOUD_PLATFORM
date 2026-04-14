import { Component, inject } from '@angular/core';
import { MAT_DIALOG_DATA, MatDialogModule } from '@angular/material/dialog';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { DatePipe, JsonPipe } from '@angular/common';
import { EventResponse } from '../../core/models';
import { environment } from '../../../environments/environment';

@Component({
  selector: 'app-event-snapshot-dialog',
  standalone: true,
  imports: [MatDialogModule, MatButtonModule, MatIconModule, DatePipe, JsonPipe],
  template: `
    <h2 mat-dialog-title style="color: var(--text-primary);">Event Detail</h2>
    <mat-dialog-content>
      <div class="space-y-4">
        @if (fullSnapshotUrl) {
          <div class="rounded-xl overflow-hidden cyber-border" style="background: #000;">
            <img [src]="fullSnapshotUrl" alt="Detection Snapshot" class="w-full object-contain max-h-96" />
          </div>
        } @else {
          <div class="rounded-xl p-8 flex flex-col items-center gap-2" style="background: var(--bg-input); border: 1px solid var(--border-color);">
            <mat-icon style="color: var(--text-muted); font-size: 48px; width: 48px; height: 48px;">image_not_supported</mat-icon>
            <span class="text-sm" style="color: var(--text-muted);">No snapshot available</span>
          </div>
        }

        <div class="grid grid-cols-2 gap-4">
          <div class="rounded-lg p-3" style="background: var(--bg-input);">
            <p class="text-xs uppercase" style="color: var(--text-muted);">Event Type</p>
            <p class="text-sm font-medium mt-1" style="color: var(--accent-orange);">{{ data.event_type }}</p>
          </div>
          <div class="rounded-lg p-3" style="background: var(--bg-input);">
            <p class="text-xs uppercase" style="color: var(--text-muted);">Confidence</p>
            <p class="text-sm font-medium mt-1" style="color: var(--accent-green);">{{ data.confidence != null ? (data.confidence * 100).toFixed(1) + '%' : '--' }}</p>
          </div>
          <div class="rounded-lg p-3" style="background: var(--bg-input);">
            <p class="text-xs uppercase" style="color: var(--text-muted);">Pipeline</p>
            <p class="text-xs font-mono mt-1" style="color: var(--accent-cyan);">{{ data.pipeline_id }}</p>
          </div>
          <div class="rounded-lg p-3" style="background: var(--bg-input);">
            <p class="text-xs uppercase" style="color: var(--text-muted);">Timestamp</p>
            <p class="text-sm mt-1" style="color: var(--text-secondary);">{{ data.created_at | date:'medium' }}</p>
          </div>
        </div>

        @if (data.payload) {
          <div class="rounded-lg p-3" style="background: var(--bg-input);">
            <p class="text-xs uppercase mb-2" style="color: var(--text-muted);">Detection Payload</p>
            <pre class="text-xs font-mono overflow-auto max-h-40" style="color: var(--text-secondary);">{{ data.payload | json }}</pre>
          </div>
        }
      </div>
    </mat-dialog-content>
    <mat-dialog-actions align="end">
      <button mat-button mat-dialog-close style="color: var(--text-muted);">Close</button>
    </mat-dialog-actions>
  `,
})
export class EventSnapshotDialogComponent {
  data: EventResponse = inject(MAT_DIALOG_DATA);

  get fullSnapshotUrl(): string | null {
    const url = this.data.snapshot_url;
    if (!url) return null;
    if (url.startsWith('http')) return url;
    const base = environment.apiUrl.replace(/\/api\/v1\/?$/, '');
    return `${base}${url.startsWith('/') ? url : '/' + url}`;
  }
}
