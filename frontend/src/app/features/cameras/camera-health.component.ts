import { Component, inject, OnInit, signal, computed } from '@angular/core';
import { CommonModule } from '@angular/common';
import { MatTableModule } from '@angular/material/table';
import { MatIconModule } from '@angular/material/icon';
import { AppBreadcrumbComponent } from '../../shared/components/app-breadcrumb/app-breadcrumb.component';
import { EnterpriseFeaturesService, CameraHealth } from '../../core/services/enterprise-features.service';

@Component({
  selector: 'app-camera-health',
  standalone: true,
  imports: [CommonModule, MatTableModule, MatIconModule, AppBreadcrumbComponent],
  template: `
    <div class="page-container">
      <app-breadcrumb />

      <div class="page-header mt-4">
        <div class="page-header-title flex items-center gap-3">
          <div class="w-10 h-10 rounded-xl bg-purple-500/15 flex items-center justify-center text-purple-400">
            <mat-icon>monitor_heart</mat-icon>
          </div>
          <div>
            <h1 class="page-title">Camera Health & Network Operations</h1>
            <p class="page-subtitle">Monitor camera uptime, stability scores, and network connectivity issues.</p>
          </div>
        </div>
      </div>

      <div class="stats-grid mb-6">
        <div class="stat-card">
          <div class="stat-card-icon bg-green-500/15 text-green-500"><mat-icon>videocam</mat-icon></div>
          <div>
            <p class="stat-card-label">Total Cameras Analyzed</p>
            <p class="stat-card-value text-green-500">{{ cameras().length }}</p>
          </div>
        </div>
        <div class="stat-card">
          <div class="stat-card-icon bg-red-500/15 text-red-500"><mat-icon>videocam_off</mat-icon></div>
          <div>
            <p class="stat-card-label">Avg Connection Drops</p>
            <p class="stat-card-value text-red-500">{{ avgDrops() | number:'1.0-1' }}</p>
          </div>
        </div>
        <div class="stat-card">
          <div class="stat-card-icon bg-orange-500/15 text-orange-500"><mat-icon>network_ping</mat-icon></div>
          <div>
            <p class="stat-card-label">Avg Frame Rate (FPS)</p>
            <p class="stat-card-value">{{ avgFps() | number:'1.0-1' }}</p>
          </div>
        </div>
      </div>

      <div class="rounded-xl overflow-hidden border border-border bg-card">
        <table mat-table [dataSource]="cameras()" class="w-full">
          <ng-container matColumnDef="camera">
            <th mat-header-cell *matHeaderCellDef class="!text-xs uppercase">Camera</th>
            <td mat-cell *matCellDef="let c" class="font-medium">{{ c.name || (c.camera_id | slice:0:8) }}</td>
          </ng-container>
          <ng-container matColumnDef="fps">
            <th mat-header-cell *matHeaderCellDef class="!text-xs uppercase">Avg FPS</th>
            <td mat-cell *matCellDef="let c" class="text-xs" [class.text-red-400]="c.fps < 10">{{ c.fps | number:'1.1-1' }}</td>
          </ng-container>
          <ng-container matColumnDef="blur_score">
            <th mat-header-cell *matHeaderCellDef class="!text-xs uppercase">Blur Score</th>
            <td mat-cell *matCellDef="let c" class="text-xs">{{ c.blur_score | number:'1.1-1' }}</td>
          </ng-container>
          <ng-container matColumnDef="brightness_score">
            <th mat-header-cell *matHeaderCellDef class="!text-xs uppercase">Brightness</th>
            <td mat-cell *matCellDef="let c" class="text-xs">{{ c.brightness_score | number:'1.1-1' }}</td>
          </ng-container>
          <ng-container matColumnDef="drops">
            <th mat-header-cell *matHeaderCellDef class="!text-xs uppercase">Connection Drops</th>
            <td mat-cell *matCellDef="let c" class="text-xs font-mono" [class.text-red-400]="c.drops > 0">{{ c.drops }}</td>
          </ng-container>

          <tr mat-header-row *matHeaderRowDef="columns"></tr>
          <tr mat-row *matRowDef="let row; columns: columns" class="hover-row"></tr>
        </table>
      </div>
    </div>
  `
})
export class CameraHealthComponent implements OnInit {
  private enterpriseService = inject(EnterpriseFeaturesService);

  columns = ['camera', 'fps', 'blur_score', 'brightness_score', 'drops'];
  cameras = signal<CameraHealth[]>([]);

  avgDrops = computed(() => {
    const list = this.cameras();
    if (list.length === 0) return 0;
    return list.reduce((sum, c) => sum + c.drops, 0) / list.length;
  });

  avgFps = computed(() => {
    const list = this.cameras();
    if (list.length === 0) return 0;
    return list.reduce((sum, c) => sum + c.fps, 0) / list.length;
  });

  ngOnInit() {
    this.enterpriseService.getCameraHealth(24).subscribe(res => {
      this.cameras.set(res);
    });
  }
}
