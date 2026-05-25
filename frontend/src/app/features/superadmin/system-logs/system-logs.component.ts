import { Component, inject, OnInit, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { DatePipe } from '@angular/common';
import { MatIconModule } from '@angular/material/icon';
import { MatButtonModule } from '@angular/material/button';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { environment } from '../../../../environments/environment';

type ServiceKey = 'api' | 'database' | 'redis' | 'gpu' | 'metrics';

interface ServiceStatus {
  key: ServiceKey;
  icon: string;
  status: 'online' | 'offline' | 'checking';
  detail: string;
}

const SVC_NAME_KEYS: Record<ServiceKey, string> = {
  api: 'SYSTEM_LOGS.SVC_API',
  database: 'SYSTEM_LOGS.SVC_DATABASE',
  redis: 'SYSTEM_LOGS.SVC_REDIS',
  gpu: 'SYSTEM_LOGS.SVC_GPU',
  metrics: 'SYSTEM_LOGS.SVC_METRICS',
};

@Component({
  selector: 'app-system-logs',
  standalone: true,
  imports: [MatIconModule, MatButtonModule, DatePipe, TranslateModule],
  template: `
    <div class="space-y-6">
      <div class="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-4">
        <div class="min-w-0">
          <h1 class="text-2xl font-bold text-primary">{{ 'SYSTEM_LOGS.TITLE' | translate }}</h1>
          <p class="text-sm mt-1 text-muted">{{ 'SYSTEM_LOGS.SUBTITLE' | translate }}</p>
        </div>
        <button mat-stroked-button class="btn-cyber-secondary shrink-0" (click)="refresh()">
          <mat-icon class="mr-1 !text-lg" aria-hidden="true">refresh</mat-icon>
          {{ 'SYSTEM_LOGS.REFRESH' | translate }}
        </button>
      </div>

      <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        @for (svc of services(); track svc.key) {
          <div class="rounded-xl p-5 cyber-border" style="background: var(--bg-card);">
            <div class="flex items-center gap-3 mb-3">
              <div
                class="w-10 h-10 rounded-lg flex items-center justify-center"
                [style.background]="svc.status === 'online' ? 'rgba(16,185,129,0.15)' : 'rgba(239,68,68,0.15)'"
              >
                <mat-icon [style.color]="svc.status === 'online' ? 'var(--accent-green)' : 'var(--accent-red)'">{{
                  svc.icon
                }}</mat-icon>
              </div>
              <div class="flex-1 min-w-0">
                <p class="text-sm font-semibold text-primary">{{ nameKey(svc.key) | translate }}</p>
                <p class="text-xs text-muted truncate">{{ svc.detail }}</p>
              </div>
              <div
                class="w-2.5 h-2.5 rounded-full shrink-0"
                [class]="svc.status === 'online' ? 'animate-pulse-glow' : ''"
                [style.background]="
                  svc.status === 'online'
                    ? 'var(--accent-green)'
                    : svc.status === 'checking'
                      ? 'var(--accent-orange)'
                      : 'var(--accent-red)'
                "
              ></div>
            </div>
          </div>
        }
      </div>

      @if (lastChecked()) {
        <p class="text-xs text-center text-muted">
          {{ 'SYSTEM_LOGS.LAST_CHECKED' | translate: { time: (lastChecked() | date: 'medium') } }}
        </p>
      }
    </div>
  `,
})
export class SystemLogsComponent implements OnInit {
  private http = inject(HttpClient);
  private translate = inject(TranslateService);
  services = signal<ServiceStatus[]>([]);
  lastChecked = signal<Date | null>(null);

  nameKey(key: ServiceKey): string {
    return SVC_NAME_KEYS[key];
  }

  ngOnInit(): void {
    this.refresh();
  }

  refresh(): void {
    const base = environment.staticUrl;
    const checking = this.translate.instant('SYSTEM_LOGS.CHECKING');
    const unreachable = this.translate.instant('SYSTEM_LOGS.UNREACHABLE');
    const unknown = this.translate.instant('SYSTEM_LOGS.UNKNOWN');

    this.services.set([
      { key: 'api', icon: 'dns', status: 'checking', detail: checking },
      { key: 'database', icon: 'storage', status: 'checking', detail: checking },
      { key: 'redis', icon: 'memory', status: 'checking', detail: checking },
      { key: 'gpu', icon: 'developer_board', status: 'checking', detail: checking },
      { key: 'metrics', icon: 'analytics', status: 'checking', detail: checking },
    ]);

    this.http.get<any>(`${base}/health/detailed`).subscribe({
      next: (res) => {
        this.updateService(
          'api',
          'online',
          this.translate.instant('SYSTEM_LOGS.OVERALL_STATUS', {
            status: res.status,
            ms: res.check_duration_ms,
          }),
        );

        const db = res.components?.database;
        if (db) {
          this.updateService(
            'database',
            db.status === 'healthy' ? 'online' : 'offline',
            db.response_time_ms
              ? `${db.response_time_ms}ms`
              : db.message || db.error || db.status,
          );
        }

        const redis = res.components?.redis;
        if (redis) {
          this.updateService(
            'redis',
            redis.status === 'healthy' ? 'online' : 'offline',
            redis.response_time_ms
              ? `${redis.response_time_ms}ms`
              : redis.message || redis.error || redis.status,
          );
        }

        const gpu = res.components?.gpu;
        if (gpu) {
          const gpuOnline = gpu.status === 'available';
          this.updateService(
            'gpu',
            gpuOnline ? 'online' : 'offline',
            gpuOnline
              ? this.translate.instant('SYSTEM_LOGS.GPU_DEVICES', {
                  name: gpu.device_name,
                  count: gpu.device_count,
                })
              : gpu.status,
          );
        }
      },
      error: () => {
        this.updateService('api', 'offline', unreachable);
        this.updateService('database', 'offline', unknown);
        this.updateService('redis', 'offline', unknown);
        this.updateService('gpu', 'offline', unknown);
      },
    });

    this.http.get(`${base}/metrics`, { responseType: 'text' }).subscribe({
      next: (text) => {
        const lines = text.split('\n').filter((l) => l && !l.startsWith('#')).length;
        this.updateService(
          'metrics',
          'online',
          this.translate.instant('SYSTEM_LOGS.METRIC_SERIES', { count: lines }),
        );
      },
      error: () => this.updateService('metrics', 'offline', unreachable),
    });

    this.lastChecked.set(new Date());
  }

  private updateService(key: ServiceKey, status: 'online' | 'offline', detail: string): void {
    this.services.update((svcs) => svcs.map((s) => (s.key === key ? { ...s, status, detail } : s)));
  }
}
