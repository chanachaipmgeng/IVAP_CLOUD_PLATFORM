import { Component, inject, OnInit, signal } from '@angular/core';
import { DatePipe, DecimalPipe, SlicePipe } from '@angular/common';
import { MatTableModule } from '@angular/material/table';
import { MatIconModule } from '@angular/material/icon';
import { MatButtonModule } from '@angular/material/button';
import { ToastrService } from 'ngx-toastr';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { AppBreadcrumbComponent } from '../../../shared/components/app-breadcrumb/app-breadcrumb.component';
import { AppBadgeComponent } from '../../../shared/components/app-badge/app-badge.component';
import { SkeletonLoaderComponent } from '../../../shared/components/skeleton-loader/skeleton-loader.component';
import { EmptyStateComponent } from '../../../shared/components/empty-state/empty-state.component';
import {
  EnterpriseFeaturesService,
  DriftAlert,
} from '../../../core/services/enterprise-features.service';

@Component({
  selector: 'app-drift-alerts',
  standalone: true,
  imports: [
    DatePipe,
    DecimalPipe,
    SlicePipe,
    MatTableModule,
    MatIconModule,
    MatButtonModule,
    TranslateModule,
    AppBreadcrumbComponent,
    AppBadgeComponent,
    SkeletonLoaderComponent,
    EmptyStateComponent,
  ],
  template: `
    <div class="page-container">
      <app-breadcrumb />

      <div class="page-header mt-4">
        <div class="page-header-title flex items-center gap-3">
          <div class="icon-tile icon-tile--md w-10 h-10 rounded-xl bg-orange-500/15 text-orange-400">
            <mat-icon>trending_down</mat-icon>
          </div>
          <div>
            <h1 class="page-title">{{ 'DRIFT_ALERTS.TITLE' | translate }}</h1>
            <p class="page-subtitle">{{ 'DRIFT_ALERTS.SUBTITLE' | translate }}</p>
          </div>
        </div>
      </div>

      @if (loading()) {
        <app-skeleton-loader type="table" [count]="5" />
      } @else if (alerts().length === 0) {
        <app-empty-state
          icon="trending_down"
          [title]="'DRIFT_ALERTS.EMPTY_TITLE' | translate"
          [subtitle]="'DRIFT_ALERTS.EMPTY_SUBTITLE' | translate"
        />
      } @else {
        <div class="rounded-xl overflow-hidden glass-panel-strong cyber-border-hover page-panel">
          <table mat-table [dataSource]="alerts()" class="w-full">
            <ng-container matColumnDef="pipeline">
              <th mat-header-cell *matHeaderCellDef class="!text-xs uppercase">
                {{ 'DRIFT_ALERTS.COL_PIPELINE' | translate }}
              </th>
              <td mat-cell *matCellDef="let a" class="font-medium font-mono text-xs">
                {{ a.pipeline_id ? (a.pipeline_id | slice: 0 : 8) : '—' }}
              </td>
            </ng-container>
            <ng-container matColumnDef="alert_type">
              <th mat-header-cell *matHeaderCellDef class="!text-xs uppercase">
                {{ 'DRIFT_ALERTS.COL_TYPE' | translate }}
              </th>
              <td mat-cell *matCellDef="let a">
                <app-badge [status]="a.severity === 'critical' ? 'error' : 'warning'">
                  {{ a.alert_type }}
                </app-badge>
              </td>
            </ng-container>
            <ng-container matColumnDef="metric">
              <th mat-header-cell *matHeaderCellDef class="!text-xs uppercase">
                {{ 'DRIFT_ALERTS.COL_METRIC' | translate }}
              </th>
              <td mat-cell *matCellDef="let a" class="text-xs text-secondary">
                {{ a.metric || '—' }}
                @if (a.current_value != null) {
                  ({{ a.current_value | number: '1.2-2' }})
                }
              </td>
            </ng-container>
            <ng-container matColumnDef="timestamp">
              <th mat-header-cell *matHeaderCellDef class="!text-xs uppercase">
                {{ 'DRIFT_ALERTS.COL_DETECTED' | translate }}
              </th>
              <td mat-cell *matCellDef="let a" class="text-xs">{{ a.created_at | date: 'medium' }}</td>
            </ng-container>
            <ng-container matColumnDef="actions">
              <th mat-header-cell *matHeaderCellDef class="!text-xs uppercase text-right">
                {{ 'COMMON.ACTIONS' | translate }}
              </th>
              <td mat-cell *matCellDef="let a" class="text-right">
                @if (a.status === 'open') {
                  <button mat-stroked-button class="btn-cyber-primary btn-cyber-sm" (click)="acknowledge(a.id)">
                    <mat-icon class="!text-sm">check</mat-icon>
                    {{ 'DRIFT_ALERTS.ACKNOWLEDGE' | translate }}
                  </button>
                } @else if (a.status === 'acknowledged') {
                  <button mat-stroked-button color="primary" class="btn-cyber-sm" (click)="resolve(a.id)">
                    <mat-icon class="!text-sm">done_all</mat-icon>
                    {{ 'DRIFT_ALERTS.RESOLVE' | translate }}
                  </button>
                } @else {
                  <span class="text-xs text-muted">{{ 'DRIFT_ALERTS.RESOLVED' | translate }}</span>
                }
              </td>
            </ng-container>

            <tr mat-header-row *matHeaderRowDef="columns"></tr>
            <tr mat-row *matRowDef="let row; columns: columns" class="hover-row"></tr>
          </table>
        </div>
      }
    </div>
  `,
})
export class DriftAlertsComponent implements OnInit {
  private enterpriseService = inject(EnterpriseFeaturesService);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);

  columns = ['pipeline', 'alert_type', 'metric', 'timestamp', 'actions'];
  alerts = signal<DriftAlert[]>([]);
  loading = signal(true);

  ngOnInit(): void {
    this.loadAlerts();
  }

  loadAlerts(): void {
    this.loading.set(true);
    this.enterpriseService.getDriftAlerts().subscribe({
      next: (res) => {
        this.alerts.set(res.items);
        this.loading.set(false);
      },
      error: () => {
        this.alerts.set([]);
        this.loading.set(false);
        this.toastr.error(this.translate.instant('TOAST.ERROR'));
      },
    });
  }

  acknowledge(id: string): void {
    this.enterpriseService.acknowledgeDriftAlert(id).subscribe({
      next: () => this.loadAlerts(),
      error: (err) =>
        this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR')),
    });
  }

  resolve(id: string): void {
    this.enterpriseService.resolveDriftAlert(id).subscribe({
      next: () => this.loadAlerts(),
      error: (err) =>
        this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR')),
    });
  }
}
