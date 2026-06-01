import { Component, inject, OnInit, signal, computed } from '@angular/core';
import { DecimalPipe, SlicePipe } from '@angular/common';
import { MatTableModule } from '@angular/material/table';
import { MatIconModule } from '@angular/material/icon';
import { TranslateModule } from '@ngx-translate/core';
import { SkeletonLoaderComponent } from '../../shared/components/skeleton-loader/skeleton-loader.component';
import { EmptyStateComponent } from '../../shared/components/empty-state/empty-state.component';
import { StatisticsCardComponent } from '../../shared/components/statistics-card/statistics-card.component';
import { KpiGridComponent } from '../../shared/components/kpi-grid/kpi-grid.component';
import {
  EnterpriseFeaturesService,
  CameraHealth,
} from '../../core/services/enterprise-features.service';

@Component({
  selector: 'app-camera-health',
  standalone: true,
  imports: [
    DecimalPipe,
    SlicePipe,
    MatTableModule,
    MatIconModule,
    TranslateModule,
    SkeletonLoaderComponent,
    EmptyStateComponent,
    StatisticsCardComponent,
    KpiGridComponent,
  ],
  template: `
    <div class="space-y-6">
      @if (loading()) {
        <app-skeleton-loader type="card" [count]="3" containerClass="grid grid-cols-1 md:grid-cols-3 gap-4 mb-6" />
        <app-skeleton-loader type="table" [count]="5" />
      } @else if (cameras().length === 0) {
        <app-empty-state
          icon="monitor_heart"
          [title]="'CAMERA_HEALTH.EMPTY_TITLE' | translate"
          [subtitle]="'CAMERA_HEALTH.EMPTY_SUBTITLE' | translate"
        />
      } @else {
        <app-kpi-grid [cols]="3" class="mb-6 block">
          <app-statistics-card
            tone="green"
            icon="videocam"
            [label]="'CAMERA_HEALTH.STAT_CAMERAS' | translate"
            [value]="cameras().length"
            valueColor="var(--accent-green)"
          />
          <app-statistics-card
            tone="orange"
            icon="network_ping"
            [label]="'CAMERA_HEALTH.STAT_AVG_FPS' | translate"
            [value]="avgFpsLabel()"
          />
          <app-statistics-card
            tone="cyan"
            icon="insights"
            [label]="'CAMERA_HEALTH.STAT_EVENTS' | translate"
            [value]="totalEvents()"
          />
        </app-kpi-grid>

        <div class="rounded-xl overflow-hidden ivap-panel">
          <table mat-table [dataSource]="cameras()" class="w-full">
            <ng-container matColumnDef="camera">
              <th mat-header-cell *matHeaderCellDef class="!text-xs uppercase">
                {{ 'CAMERA_HEALTH.COL_CAMERA' | translate }}
              </th>
              <td mat-cell *matCellDef="let c" class="font-medium">
                {{ c.name || (c.camera_id | slice: 0 : 8) }}
              </td>
            </ng-container>
            <ng-container matColumnDef="fps">
              <th mat-header-cell *matHeaderCellDef class="!text-xs uppercase">
                {{ 'CAMERA_HEALTH.COL_FPS' | translate }}
              </th>
              <td mat-cell *matCellDef="let c" class="text-xs" [class.text-red-400]="(c.avg_fps ?? 0) < 10">
                {{ c.avg_fps ?? 0 | number: '1.1-1' }}
              </td>
            </ng-container>
            <ng-container matColumnDef="blur_score">
              <th mat-header-cell *matHeaderCellDef class="!text-xs uppercase">
                {{ 'CAMERA_HEALTH.COL_BLUR' | translate }}
              </th>
              <td mat-cell *matCellDef="let c" class="text-xs">{{ c.blur_score ?? 0 | number: '1.1-1' }}</td>
            </ng-container>
            <ng-container matColumnDef="brightness">
              <th mat-header-cell *matHeaderCellDef class="!text-xs uppercase">
                {{ 'CAMERA_HEALTH.COL_BRIGHTNESS' | translate }}
              </th>
              <td mat-cell *matCellDef="let c" class="text-xs">{{ c.brightness ?? 0 | number: '1.1-1' }}</td>
            </ng-container>
            <ng-container matColumnDef="events">
              <th mat-header-cell *matHeaderCellDef class="!text-xs uppercase">
                {{ 'CAMERA_HEALTH.COL_EVENTS' | translate }}
              </th>
              <td mat-cell *matCellDef="let c" class="text-xs font-mono">{{ c.event_count ?? 0 }}</td>
            </ng-container>

            <tr mat-header-row *matHeaderRowDef="columns"></tr>
            <tr mat-row *matRowDef="let row; columns: columns" class="hover-row"></tr>
          </table>
        </div>
      }
    </div>
  `,
})
export class CameraHealthComponent implements OnInit {
  private enterpriseService = inject(EnterpriseFeaturesService);

  columns = ['camera', 'fps', 'blur_score', 'brightness', 'events'];
  cameras = signal<CameraHealth[]>([]);
  loading = signal(true);

  avgFps = computed(() => {
    const list = this.cameras();
    if (list.length === 0) return 0;
    return list.reduce((sum, c) => sum + (c.avg_fps ?? 0), 0) / list.length;
  });

  totalEvents = computed(() =>
    this.cameras().reduce((sum, c) => sum + (c.event_count ?? 0), 0),
  );

  avgFpsLabel = computed(() => this.avgFps().toFixed(1));

  ngOnInit(): void {
    this.enterpriseService.getCameraHealth(24).subscribe({
      next: (res) => {
        this.cameras.set(res);
        this.loading.set(false);
      },
      error: () => {
        this.cameras.set([]);
        this.loading.set(false);
      },
    });
  }
}
