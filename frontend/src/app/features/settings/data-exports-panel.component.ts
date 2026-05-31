import { Component, inject, OnInit, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { MatTableModule } from '@angular/material/table';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { AppBadgeComponent } from '../../shared/components/app-badge/app-badge.component';
import { EnterpriseFeaturesService, DataExportJob } from '../../core/services/enterprise-features.service';

@Component({
  selector: 'app-data-exports-panel',
  standalone: true,
  imports: [CommonModule, MatTableModule, MatButtonModule, MatIconModule, AppBadgeComponent],
  template: `
    <div class="space-y-6">
      <div class="flex justify-between items-center">
        <div>
          <h3 class="text-lg font-medium text-primary m-0">Data Export Jobs (GDPR)</h3>
          <p class="text-sm text-secondary m-0">Request and download bulk data exports to comply with privacy regulations.</p>
        </div>
        <button mat-flat-button class="btn-cyber-primary" (click)="requestExport()">
          <mat-icon>add_task</mat-icon> New Export
        </button>
      </div>

      <div class="rounded-xl overflow-hidden border border-border bg-card">
        <table mat-table [dataSource]="jobs()" class="w-full">
          <ng-container matColumnDef="id">
            <th mat-header-cell *matHeaderCellDef class="!text-xs uppercase">Job ID</th>
            <td mat-cell *matCellDef="let j" class="font-mono text-xs">{{ j.id | slice:0:8 }}</td>
          </ng-container>
          <ng-container matColumnDef="status">
            <th mat-header-cell *matHeaderCellDef class="!text-xs uppercase">Status</th>
            <td mat-cell *matCellDef="let j">
              <app-badge [status]="j.status === 'completed' ? 'success' : (j.status === 'failed' ? 'error' : 'info')">
                {{ j.status }}
              </app-badge>
            </td>
          </ng-container>
          <ng-container matColumnDef="created_at">
            <th mat-header-cell *matHeaderCellDef class="!text-xs uppercase">Requested At</th>
            <td mat-cell *matCellDef="let j" class="text-xs">{{ j.created_at | date:'medium' }}</td>
          </ng-container>
          <ng-container matColumnDef="actions">
            <th mat-header-cell *matHeaderCellDef class="!text-xs uppercase text-right">Actions</th>
            <td mat-cell *matCellDef="let j" class="text-right">
              @if (j.status === 'completed' && j.file_url) {
                <a mat-stroked-button class="btn-cyber-secondary btn-cyber-sm" [href]="j.file_url" target="_blank">
                  <mat-icon class="!text-sm">download</mat-icon> Download ZIP
                </a>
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
export class DataExportsPanelComponent implements OnInit {
  private enterpriseService = inject(EnterpriseFeaturesService);

  columns = ['id', 'status', 'created_at', 'actions'];
  jobs = signal<DataExportJob[]>([]);

  ngOnInit() {
    this.loadJobs();
  }

  loadJobs() {
    this.enterpriseService.getDataExportJobs(50).subscribe(res => {
      this.jobs.set(res);
    });
  }

  requestExport() {
    this.enterpriseService.createDataExportJob('full_tenant_export', {}).subscribe(() => {
      this.loadJobs();
    });
  }
}
