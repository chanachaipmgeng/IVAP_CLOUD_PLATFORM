import { DatePipe } from '@angular/common';
import { Component, DestroyRef, inject, input, OnInit, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { MatTableModule } from '@angular/material/table';
import { MatTooltipModule } from '@angular/material/tooltip';
import { ToastrService } from 'ngx-toastr';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { finalize, forkJoin } from 'rxjs';
import { interval, switchMap, take } from 'rxjs';
import {
  WorkerControlService,
  WorkerHeartbeatPayload,
  WorkerReloadResultRow,
} from '../../../core/services/worker-control.service';

@Component({
  selector: 'app-worker-model-reload-panel',
  standalone: true,
  host: {
    '[attr.data-surface]': 'surface()',
  },
  imports: [
    DatePipe,
    MatButtonModule,
    MatIconModule,
    MatProgressSpinnerModule,
    MatTableModule,
    MatTooltipModule,
    TranslateModule,
  ],
  templateUrl: './worker-model-reload-panel.component.html',
  styleUrl: './worker-model-reload-panel.component.scss',
})
export class WorkerModelReloadPanelComponent implements OnInit {
  /** `m3` = stock Material (Settings worker tab); default `cyber` for Observability shell. */
  surface = input<'cyber' | 'm3'>('cyber');
  private workerControl = inject(WorkerControlService);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);
  private destroyRef = inject(DestroyRef);

  workers = signal<WorkerHeartbeatPayload[]>([]);
  reloadResults = signal<WorkerReloadResultRow[]>([]);
  loading = signal(false);
  reloadBusy = signal(false);

  workerCols = [
    'worker_id',
    'pipelines',
    'previews',
    'enroll',
    'playground',
    'rss',
    'cpu',
    'ts',
  ];
  resultCols = ['worker_id', 'result', 'ts'];

  ngOnInit(): void {
    this.refreshAll();
  }

  refreshAll(): void {
    this.loading.set(true);
    forkJoin({
      stats: this.workerControl.getStats(),
      results: this.workerControl.getReloadResults(),
    })
      .pipe(finalize(() => this.loading.set(false)))
      .subscribe({
        next: ({ stats, results }) => {
          this.workers.set(stats.workers ?? []);
          this.reloadResults.set(results.results ?? []);
        },
        error: (err) => {
          this.toastr.error(
            err.error?.detail || this.translate.instant('WORKER_RELOAD.ERR_STATS'),
            this.translate.instant('WORKER_RELOAD.ERR_TITLE'),
          );
        },
      });
  }

  reloadModels(): void {
    if (this.reloadBusy()) return;
    this.reloadBusy.set(true);
    this.workerControl
      .postReloadModels()
      .pipe(finalize(() => this.reloadBusy.set(false)))
      .subscribe({
        next: (res) => {
          this.toastr.success(
            this.translate.instant('WORKER_RELOAD.TOAST_PUBLISHED', {
              count: res.published,
            }),
            this.translate.instant('WORKER_RELOAD.TOAST_TITLE'),
          );
          this.pollReloadResults();
        },
        error: (err) => {
          this.toastr.error(
            err.error?.detail || this.translate.instant('WORKER_RELOAD.ERR_RELOAD'),
            this.translate.instant('WORKER_RELOAD.ERR_TITLE'),
          );
        },
      });
  }

  /** ดึงผลรีโหลดซ้ำสั้น ๆ หลัง publish (worker เขียน Redis แยก process) */
  private pollReloadResults(): void {
    interval(600)
      .pipe(
        take(14),
        switchMap(() => this.workerControl.getReloadResults()),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe({
        next: (res) => this.reloadResults.set(res.results ?? []),
        error: () => {},
      });
  }

  resultTranslateKey(code: string | undefined): string {
    const c = (code || 'unknown').replace(/[^a-z0-9_]/gi, '_');
    const base = 'WORKER_RELOAD.RESULT_LABEL';
    const full = `${base}.${c}`;
    const hit = this.translate.instant(full);
    return hit !== full ? full : `${base}.unknown`;
  }

  num(v: unknown): string {
    if (v === null || v === undefined) return '—';
    if (typeof v === 'number' && Number.isFinite(v)) return String(v);
    return '—';
  }

  resultCode(r: WorkerReloadResultRow): string {
    return typeof r.result === 'string' ? r.result : '';
  }

  isReloaded(r: WorkerReloadResultRow): boolean {
    return this.resultCode(r) === 'reloaded';
  }

  isSkipped(r: WorkerReloadResultRow): boolean {
    return this.resultCode(r).startsWith('skipped');
  }

  isErrorResult(r: WorkerReloadResultRow): boolean {
    return this.resultCode(r) === 'error';
  }
}
