import { Component, inject, OnInit, signal } from '@angular/core';
import { DatePipe, SlicePipe } from '@angular/common';
import { MatTableModule } from '@angular/material/table';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { ToastrService } from 'ngx-toastr';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { AppBadgeComponent } from '../../shared/components/app-badge/app-badge.component';
import { EnterpriseFeaturesService } from '../../core/services/enterprise-features.service';
import { DataExportJobResponse } from '../../core/models/enterprise.model';
import { resolveApiMediaUrl } from '../../core/utils/api-media-url';

@Component({
  selector: 'app-data-exports-panel',
  standalone: true,
  imports: [
    DatePipe,
    SlicePipe,
    MatTableModule,
    MatButtonModule,
    MatIconModule,
    TranslateModule,
    AppBadgeComponent,
  ],
  template: `
    <div class="space-y-6">
      <div class="flex justify-between items-center gap-4 flex-wrap">
        <div>
          <h3 class="text-lg font-medium text-primary m-0">{{ 'DATA_EXPORTS.TITLE' | translate }}</h3>
          <p class="text-sm text-secondary m-0">{{ 'DATA_EXPORTS.SUBTITLE' | translate }}</p>
        </div>
        <button mat-flat-button class="btn-cyber-primary" [disabled]="creating()" (click)="requestExport()">
          <mat-icon>add_task</mat-icon>
          {{ 'DATA_EXPORTS.NEW' | translate }}
        </button>
      </div>

      <div class="rounded-xl overflow-hidden glass-panel-strong cyber-border-hover page-panel">
        <table mat-table [dataSource]="jobs()" class="w-full">
          <ng-container matColumnDef="id">
            <th mat-header-cell *matHeaderCellDef class="!text-xs uppercase">
              {{ 'DATA_EXPORTS.COL_ID' | translate }}
            </th>
            <td mat-cell *matCellDef="let j" class="font-mono text-xs">{{ j.id | slice: 0 : 8 }}</td>
          </ng-container>
          <ng-container matColumnDef="type">
            <th mat-header-cell *matHeaderCellDef class="!text-xs uppercase">
              {{ 'DATA_EXPORTS.COL_TYPE' | translate }}
            </th>
            <td mat-cell *matCellDef="let j" class="text-xs">{{ j.export_type }}</td>
          </ng-container>
          <ng-container matColumnDef="status">
            <th mat-header-cell *matHeaderCellDef class="!text-xs uppercase">
              {{ 'DATA_EXPORTS.COL_STATUS' | translate }}
            </th>
            <td mat-cell *matCellDef="let j">
              <app-badge
                [status]="j.status === 'completed' ? 'success' : j.status === 'failed' ? 'error' : 'info'"
              >
                {{ j.status }}
              </app-badge>
            </td>
          </ng-container>
          <ng-container matColumnDef="created_at">
            <th mat-header-cell *matHeaderCellDef class="!text-xs uppercase">
              {{ 'DATA_EXPORTS.COL_REQUESTED' | translate }}
            </th>
            <td mat-cell *matCellDef="let j" class="text-xs">{{ j.created_at | date: 'medium' }}</td>
          </ng-container>
          <ng-container matColumnDef="actions">
            <th mat-header-cell *matHeaderCellDef class="!text-xs uppercase text-right">
              {{ 'COMMON.ACTIONS' | translate }}
            </th>
            <td mat-cell *matCellDef="let j" class="text-right">
              @if (j.status === 'completed' && j.file_path) {
                <a
                  mat-stroked-button
                  class="btn-cyber-secondary btn-cyber-sm"
                  [href]="downloadUrl(j.file_path)"
                  target="_blank"
                  rel="noopener"
                >
                  <mat-icon class="!text-sm">download</mat-icon>
                  {{ 'DATA_EXPORTS.DOWNLOAD' | translate }}
                </a>
              }
            </td>
          </ng-container>

          <tr mat-header-row *matHeaderRowDef="columns"></tr>
          <tr mat-row *matRowDef="let row; columns: columns" class="hover-row"></tr>
        </table>
      </div>
    </div>
  `,
})
export class DataExportsPanelComponent implements OnInit {
  private enterpriseService = inject(EnterpriseFeaturesService);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);

  columns = ['id', 'type', 'status', 'created_at', 'actions'];
  jobs = signal<DataExportJobResponse[]>([]);
  creating = signal(false);

  ngOnInit(): void {
    this.loadJobs();
  }

  loadJobs(): void {
    this.enterpriseService.getDataExportJobs(50).subscribe({
      next: (res) => this.jobs.set(res),
      error: () => this.toastr.error(this.translate.instant('TOAST.ERROR')),
    });
  }

  downloadUrl(filePath: string): string {
    return resolveApiMediaUrl(filePath) ?? filePath;
  }

  requestExport(): void {
    this.creating.set(true);
    this.enterpriseService.createDataExportJob('gdpr_full', {}).subscribe({
      next: () => {
        this.creating.set(false);
        this.toastr.success(this.translate.instant('DATA_EXPORTS.QUEUED'));
        this.loadJobs();
      },
      error: (err) => {
        this.creating.set(false);
        this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR'));
      },
    });
  }
}
