import { Component, inject, OnInit, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { MatTableModule } from '@angular/material/table';
import { MatIconModule } from '@angular/material/icon';
import { MatButtonModule } from '@angular/material/button';
import { AppBreadcrumbComponent } from '../../../shared/components/app-breadcrumb/app-breadcrumb.component';
import { AppBadgeComponent } from '../../../shared/components/app-badge/app-badge.component';

import { EnterpriseFeaturesService, DriftAlert } from '../../../core/services/enterprise-features.service';

@Component({
  selector: 'app-drift-alerts',
  standalone: true,
  imports: [CommonModule, MatTableModule, MatIconModule, MatButtonModule, AppBreadcrumbComponent, AppBadgeComponent],
  template: `
    <div class="page-container">
      <app-breadcrumb />

      <div class="page-header mt-4">
        <div class="page-header-title flex items-center gap-3">
          <div class="w-10 h-10 rounded-xl bg-orange-500/15 flex items-center justify-center text-orange-400">
            <mat-icon>trending_down</mat-icon>
          </div>
          <div>
            <h1 class="page-title">Model Data Drift Alerts</h1>
            <p class="page-subtitle">Acknowledge MLOps alerts when model performance degrades due to data drift.</p>
          </div>
        </div>
      </div>

      <div class="rounded-xl overflow-hidden border border-border bg-card">
        <table mat-table [dataSource]="alerts()" class="w-full">
          <ng-container matColumnDef="pipeline">
            <th mat-header-cell *matHeaderCellDef class="!text-xs uppercase">Pipeline / Model</th>
            <td mat-cell *matCellDef="let a" class="font-medium">{{ a.pipeline_id | slice:0:8 }}</td>
          </ng-container>
          <ng-container matColumnDef="alert_type">
            <th mat-header-cell *matHeaderCellDef class="!text-xs uppercase">Type</th>
            <td mat-cell *matCellDef="let a">
              <app-badge [status]="a.alert_type === 'data_drift' ? 'error' : 'warning'">{{ a.alert_type }}</app-badge>
            </td>
          </ng-container>
          <ng-container matColumnDef="metric">
            <th mat-header-cell *matHeaderCellDef class="!text-xs uppercase">Drift Metric</th>
            <td mat-cell *matCellDef="let a" class="text-xs text-secondary">{{ a.metric_name }} ({{ a.metric_value | number:'1.2-2' }})</td>
          </ng-container>
          <ng-container matColumnDef="timestamp">
            <th mat-header-cell *matHeaderCellDef class="!text-xs uppercase">Detected At</th>
            <td mat-cell *matCellDef="let a" class="text-xs">{{ a.created_at | date:'medium' }}</td>
          </ng-container>
          <ng-container matColumnDef="actions">
            <th mat-header-cell *matHeaderCellDef class="!text-xs uppercase text-right">Actions</th>
            <td mat-cell *matCellDef="let a" class="text-right">
              @if (a.status === 'pending') {
                <button mat-stroked-button class="btn-cyber-primary btn-cyber-sm" (click)="acknowledge(a.id)">
                  <mat-icon class="!text-sm">check</mat-icon> Acknowledge
                </button>
              } @else if (a.status === 'acknowledged') {
                <button mat-stroked-button color="primary" class="btn-cyber-sm" (click)="resolve(a.id)">
                  <mat-icon class="!text-sm">done_all</mat-icon> Resolve
                </button>
              } @else {
                <span class="text-xs text-muted">Resolved</span>
              }
            </td>
          </ng-container>

          <tr mat-header-row *matHeaderRowDef="columns"></tr>
          <tr mat-row *matRowDef="let row; columns: columns" class="hover-row"></tr>
        </table>
      </div>
    </div>
  `
})
export class DriftAlertsComponent implements OnInit {
  private enterpriseService = inject(EnterpriseFeaturesService);

  columns = ['pipeline', 'alert_type', 'metric', 'timestamp', 'actions'];
  alerts = signal<DriftAlert[]>([]);

  ngOnInit() {
    this.loadAlerts();
  }

  loadAlerts() {
    this.enterpriseService.getDriftAlerts().subscribe(res => {
      this.alerts.set(res.items);
    });
  }

  acknowledge(id: string) {
    this.enterpriseService.acknowledgeDriftAlert(id).subscribe(() => {
      this.loadAlerts();
    });
  }

  resolve(id: string) {
    this.enterpriseService.resolveDriftAlert(id).subscribe(() => {
      this.loadAlerts();
    });
  }
}
