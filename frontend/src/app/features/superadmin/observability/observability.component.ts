import { Component, inject, OnInit, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { MatCardModule } from '@angular/material/card';
import { MatIconModule } from '@angular/material/icon';
import { MatTableModule } from '@angular/material/table';
import { TranslateModule } from '@ngx-translate/core';
import { environment } from '../../../../environments/environment';
import { WorkerModelReloadPanelComponent } from '../../../shared/components/worker-model-reload-panel/worker-model-reload-panel.component';

@Component({
  selector: 'app-observability',
  standalone: true,
  imports: [
    MatCardModule,
    MatIconModule,
    MatTableModule,
    WorkerModelReloadPanelComponent,
    TranslateModule,
  ],
  template: `
    <div class="space-y-6 max-w-5xl">
      <div>
        <h1 class="text-2xl font-bold text-primary">{{ 'OBSERVABILITY.TITLE' | translate }}</h1>
        <p class="text-sm mt-1 text-muted">{{ 'OBSERVABILITY.SUBTITLE' | translate }}</p>
      </div>

      @if (error()) {
        <div
          class="rounded-xl p-4 cyber-border text-sm"
          role="alert"
          style="color: var(--accent-red);"
        >{{ error() }}</div>
      }

      <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div class="rounded-xl p-5 cyber-border" style="background: var(--bg-card);">
          <p class="text-xs uppercase tracking-wider mb-1 text-muted">Task queue length</p>
          <p class="text-3xl font-mono font-bold" style="color: var(--accent-cyan);">{{ data()?.task_queue_length ?? '—' }}</p>
          <p class="text-[10px] font-mono mt-2 truncate text-muted">{{ data()?.task_queue_key }}</p>
        </div>
        <div class="rounded-xl p-5 cyber-border" style="background: var(--bg-card);">
          <p class="text-xs uppercase tracking-wider mb-1 text-muted">Workers (heartbeat keys)</p>
          <p class="text-3xl font-mono font-bold" style="color: var(--accent-green);">{{ data()?.worker_count ?? '—' }}</p>
        </div>
      </div>

      <app-worker-model-reload-panel />

      @if ((data()?.worker_heartbeats?.length ?? 0) > 0) {
        <div class="rounded-xl cyber-border overflow-hidden" style="background: var(--bg-card);">
          <table mat-table [dataSource]="data()!.worker_heartbeats" class="w-full">
            <ng-container matColumnDef="key">
              <th mat-header-cell *matHeaderCellDef class="!text-xs">Key</th>
              <td mat-cell *matCellDef="let row" class="font-mono text-xs">{{ row.key }}</td>
            </ng-container>
            <ng-container matColumnDef="preview">
              <th mat-header-cell *matHeaderCellDef class="!text-xs">Payload preview</th>
              <td mat-cell *matCellDef="let row" class="text-xs truncate max-w-md">{{ row.payload_preview }}</td>
            </ng-container>
            <tr mat-header-row *matHeaderRowDef="cols; sticky: true"></tr>
            <tr mat-row *matRowDef="let row; columns: cols"></tr>
          </table>
        </div>
      }
    </div>
  `,
})
export class ObservabilityComponent implements OnInit {
  private http = inject(HttpClient);
  data = signal<{
    task_queue_key: string;
    task_queue_length: number;
    worker_count: number;
    worker_heartbeats: { key: string; payload_preview: string }[];
  } | null>(null);
  error = signal<string | null>(null);
  cols = ['key', 'preview'];

  ngOnInit(): void {
    this.http.get(`${environment.apiUrl}/superadmin/observability`).subscribe({
      next: (res) => this.data.set(res as any),
      error: (err) => this.error.set(err.error?.detail || 'Failed to load'),
    });
  }
}
