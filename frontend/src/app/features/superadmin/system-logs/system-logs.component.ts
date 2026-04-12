import { Component, inject, OnInit, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { DatePipe } from '@angular/common';
import { MatIconModule } from '@angular/material/icon';
import { MatButtonModule } from '@angular/material/button';
import { environment } from '../../../../environments/environment';

interface ServiceStatus {
  name: string;
  icon: string;
  status: 'online' | 'offline' | 'checking';
  detail: string;
}

@Component({
  selector: 'app-system-logs',
  standalone: true,
  imports: [MatIconModule, MatButtonModule, DatePipe],
  template: `
    <div class="space-y-6">
      <div class="flex items-center justify-between">
        <div>
          <h1 class="text-2xl font-bold" style="color: var(--text-primary);">System Health</h1>
          <p class="text-sm mt-1" style="color: var(--text-muted);">Platform services status and monitoring</p>
        </div>
        <button mat-stroked-button class="!rounded-xl !border-gray-700 !text-gray-400" (click)="refresh()">
          <mat-icon class="mr-1 !text-lg">refresh</mat-icon> Refresh
        </button>
      </div>

      <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        @for (svc of services(); track svc.name) {
          <div class="rounded-xl p-5 cyber-border" style="background: var(--bg-card);">
            <div class="flex items-center gap-3 mb-3">
              <div class="w-10 h-10 rounded-lg flex items-center justify-center"
                   [style.background]="svc.status === 'online' ? 'rgba(16,185,129,0.15)' : 'rgba(239,68,68,0.15)'">
                <mat-icon [style.color]="svc.status === 'online' ? 'var(--accent-green)' : 'var(--accent-red)'">{{ svc.icon }}</mat-icon>
              </div>
              <div class="flex-1">
                <p class="text-sm font-semibold" style="color: var(--text-primary);">{{ svc.name }}</p>
                <p class="text-xs" style="color: var(--text-muted);">{{ svc.detail }}</p>
              </div>
              <div class="w-2.5 h-2.5 rounded-full"
                   [class]="svc.status === 'online' ? 'animate-pulse-glow' : ''"
                   [style.background]="svc.status === 'online' ? 'var(--accent-green)' : svc.status === 'checking' ? 'var(--accent-orange)' : 'var(--accent-red)'"></div>
            </div>
          </div>
        }
      </div>

      @if (lastChecked()) {
        <p class="text-xs text-center" style="color: var(--text-muted);">Last checked: {{ lastChecked() | date:'medium' }}</p>
      }
    </div>
  `,
})
export class SystemLogsComponent implements OnInit {
  private http = inject(HttpClient);
  services = signal<ServiceStatus[]>([]);
  lastChecked = signal<Date | null>(null);

  ngOnInit(): void { this.refresh(); }

  refresh(): void {
    const base = environment.apiUrl.replace('/api/v1', '');

    this.services.set([
      { name: 'API Server', icon: 'dns', status: 'checking', detail: 'Checking...' },
      { name: 'Database', icon: 'storage', status: 'checking', detail: 'Checking...' },
      { name: 'Redis', icon: 'memory', status: 'checking', detail: 'Checking...' },
      { name: 'GPU', icon: 'developer_board', status: 'checking', detail: 'Checking...' },
      { name: 'Metrics Endpoint', icon: 'analytics', status: 'checking', detail: 'Checking...' },
    ]);

    this.http.get<any>(`${base}/health/detailed`).subscribe({
      next: (res) => {
        this.updateService('API Server', 'online', `Overall: ${res.status} (${res.check_duration_ms}ms)`);

        const db = res.components?.database;
        if (db) {
          this.updateService('Database', db.status === 'healthy' ? 'online' : 'offline',
            db.response_time_ms ? `${db.response_time_ms}ms` : (db.message || db.error || db.status));
        }

        const redis = res.components?.redis;
        if (redis) {
          this.updateService('Redis', redis.status === 'healthy' ? 'online' : 'offline',
            redis.response_time_ms ? `${redis.response_time_ms}ms` : (redis.message || redis.error || redis.status));
        }

        const gpu = res.components?.gpu;
        if (gpu) {
          const gpuOnline = gpu.status === 'available';
          this.updateService('GPU', gpuOnline ? 'online' : 'offline',
            gpuOnline ? `${gpu.device_name} (${gpu.device_count} device${gpu.device_count > 1 ? 's' : ''})` : gpu.status);
        }
      },
      error: () => {
        this.updateService('API Server', 'offline', 'Unreachable');
        this.updateService('Database', 'offline', 'Unknown');
        this.updateService('Redis', 'offline', 'Unknown');
        this.updateService('GPU', 'offline', 'Unknown');
      },
    });

    this.http.get(`${base}/metrics`, { responseType: 'text' }).subscribe({
      next: (text) => {
        const lines = text.split('\n').filter(l => l && !l.startsWith('#')).length;
        this.updateService('Metrics Endpoint', 'online', `${lines} metric series`);
      },
      error: () => this.updateService('Metrics Endpoint', 'offline', 'Unreachable'),
    });

    this.lastChecked.set(new Date());
  }

  private updateService(name: string, status: 'online' | 'offline', detail: string): void {
    this.services.update(svcs => svcs.map(s => s.name === name ? { ...s, status, detail } : s));
  }
}
