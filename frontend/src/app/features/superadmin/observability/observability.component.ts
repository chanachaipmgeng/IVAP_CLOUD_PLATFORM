import { Component, inject, OnInit, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { MatIconModule } from '@angular/material/icon';
import { MatTableModule } from '@angular/material/table';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { environment } from '../../../../environments/environment';
import { WorkerModelReloadPanelComponent } from '../../../shared/components/worker-model-reload-panel/worker-model-reload-panel.component';
import { SkeletonLoaderComponent } from '../../../shared/components/skeleton-loader/skeleton-loader.component';
import { DatePipe } from '@angular/common';
import { EnterpriseService } from '../../../core/services/enterprise.service';
import { WorkerNodeResponse } from '../../../core/models';

@Component({
  selector: 'app-observability',
  standalone: true,
  imports: [
    MatIconModule,
    MatTableModule,
    WorkerModelReloadPanelComponent,
    TranslateModule,
    SkeletonLoaderComponent,
    DatePipe,
  ],
  template: `
    <div class="space-y-6 max-w-5xl px-1 sm:px-0">
      <div>
        <h1 class="text-2xl font-bold text-primary">{{ 'OBSERVABILITY.TITLE' | translate }}</h1>
        <p class="text-sm mt-1 text-muted">{{ 'OBSERVABILITY.SUBTITLE' | translate }}</p>
      </div>

      @if (loading()) {
        <app-skeleton-loader type="card" [count]="2" containerClass="grid grid-cols-1 sm:grid-cols-2 gap-4" />
        <app-skeleton-loader type="card" [count]="1" height="120px" />
      } @else if (error()) {
        <div class="rounded-xl p-4 cyber-border text-sm text-primary" role="alert" style="color: var(--accent-red);">
          {{ error() }}
        </div>
      } @else {
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div class="rounded-xl p-5 cyber-border" style="background: var(--bg-card);">
            <p class="text-xs uppercase tracking-wider mb-1 text-muted">{{ 'OBSERVABILITY.TASK_QUEUE' | translate }}</p>
            <p class="text-3xl font-mono font-bold" style="color: var(--accent-cyan);">
              {{ data()?.task_queue_length ?? '—' }}
            </p>
            <p class="text-[10px] font-mono mt-2 truncate text-muted">{{ data()?.task_queue_key }}</p>
          </div>
          <div class="rounded-xl p-5 cyber-border" style="background: var(--bg-card);">
            <p class="text-xs uppercase tracking-wider mb-1 text-muted">{{ 'OBSERVABILITY.WORKERS' | translate }}</p>
            <p class="text-3xl font-mono font-bold" style="color: var(--accent-green);">
              {{ data()?.worker_count ?? '—' }}
            </p>
          </div>
        </div>

        <app-worker-model-reload-panel />

        @if ((data()?.worker_heartbeats?.length ?? 0) > 0) {
          <div class="rounded-xl cyber-border overflow-x-auto" style="background: var(--bg-card);">
            <table mat-table [dataSource]="data()!.worker_heartbeats" class="w-full min-w-[500px]">
              <ng-container matColumnDef="key">
                <th mat-header-cell *matHeaderCellDef class="!text-xs">{{ 'OBSERVABILITY.COL_KEY' | translate }}</th>
                <td mat-cell *matCellDef="let row" class="font-mono text-xs">{{ row.key }}</td>
              </ng-container>
              <ng-container matColumnDef="preview">
                <th mat-header-cell *matHeaderCellDef class="!text-xs">{{ 'OBSERVABILITY.COL_PREVIEW' | translate }}</th>
                <td mat-cell *matCellDef="let row" class="text-xs truncate max-w-md">{{ row.payload_preview }}</td>
              </ng-container>
              <tr mat-header-row *matHeaderRowDef="cols; sticky: true"></tr>
              <tr mat-row *matRowDef="let row; columns: cols"></tr>
            </table>
          </div>
        }

        @if (workerNodes().length) {
          <div class="rounded-xl cyber-border overflow-x-auto" style="background: var(--bg-card);">
            <p class="text-xs uppercase tracking-wider px-4 pt-4 m-0 text-muted">{{ 'ENTERPRISE.WORKER_NODES_TITLE' | translate }}</p>
            <table mat-table [dataSource]="workerNodes()" class="w-full min-w-[520px]">
              <ng-container matColumnDef="worker_id">
                <th mat-header-cell *matHeaderCellDef class="!text-xs">{{ 'ENTERPRISE.WORKER_ID' | translate }}</th>
                <td mat-cell *matCellDef="let row" class="font-mono text-xs">{{ row.worker_id }}</td>
              </ng-container>
              <ng-container matColumnDef="hostname">
                <th mat-header-cell *matHeaderCellDef class="!text-xs">{{ 'ENTERPRISE.WORKER_HOST' | translate }}</th>
                <td mat-cell *matCellDef="let row" class="text-xs">{{ row.hostname || '—' }}</td>
              </ng-container>
              <ng-container matColumnDef="last_seen_at">
                <th mat-header-cell *matHeaderCellDef class="!text-xs">{{ 'ENTERPRISE.WORKER_LAST_SEEN' | translate }}</th>
                <td mat-cell *matCellDef="let row" class="text-xs whitespace-nowrap">{{ row.last_seen_at ? (row.last_seen_at | date:'medium') : '—' }}</td>
              </ng-container>
              <tr mat-header-row *matHeaderRowDef="nodeCols; sticky: true"></tr>
              <tr mat-row *matRowDef="let row; columns: nodeCols"></tr>
            </table>
          </div>
        }
      }
    </div>
  `,
})
export class ObservabilityComponent implements OnInit {
  private http = inject(HttpClient);
  private translate = inject(TranslateService);
  private enterprise = inject(EnterpriseService);
  data = signal<{
    task_queue_key: string;
    task_queue_length: number;
    worker_count: number;
    worker_heartbeats: { key: string; payload_preview: string }[];
  } | null>(null);
  error = signal<string | null>(null);
  loading = signal(true);
  cols = ['key', 'preview'];
  workerNodes = signal<WorkerNodeResponse[]>([]);
  nodeCols = ['worker_id', 'hostname', 'last_seen_at'];

  ngOnInit(): void {
    this.loading.set(true);
    this.enterprise.listWorkerNodes(true).subscribe({
      next: (nodes) => this.workerNodes.set(nodes),
      error: () => this.workerNodes.set([]),
    });
    this.http.get(`${environment.apiUrl}/superadmin/observability`).subscribe({
      next: (res) => {
        this.data.set(res as {
          task_queue_key: string;
          task_queue_length: number;
          worker_count: number;
          worker_heartbeats: { key: string; payload_preview: string }[];
        });
        this.error.set(null);
        this.loading.set(false);
      },
      error: (err) => {
        this.error.set(err.error?.detail || this.translate.instant('OBSERVABILITY.LOAD_FAILED'));
        this.loading.set(false);
      },
    });
  }
}
