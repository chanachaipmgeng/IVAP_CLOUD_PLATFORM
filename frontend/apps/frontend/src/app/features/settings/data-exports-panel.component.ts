import { Component, inject, OnInit, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { DatePipe, SlicePipe } from '@angular/common';
import { MatTableModule } from '@angular/material/table';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatSelectModule } from '@angular/material/select';
import { ToastrService } from 'ngx-toastr';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { AppBadgeComponent } from '@app/shared/components/app-badge/app-badge.component';
import { EnterpriseFeaturesService } from '@app/core/services/enterprise-features.service';
import { DataExportJobResponse } from '@app/core/models/enterprise.model';
import { resolveApiMediaUrl } from '@app/core/utils/api-media-url';
import {
  buildDataExportFilter,
  EXPORT_EVENT_STATUS_OPTIONS,
  exportTypeSupportsEventFilter,
  formatExportFilterSummary,
} from '@app/core/utils/export-job-filter.util';
import { IvapFormFieldDirective } from '@app/shared/components/ivap-form-field/ivap-form-field.directive';

@Component({
  selector: 'app-data-exports-panel',
  standalone: true,
  host: { class: 'ivap-m3-native block' },
  imports: [
    ReactiveFormsModule,
    DatePipe,
    SlicePipe,
    MatTableModule,
    MatButtonModule,
    MatIconModule,
    MatFormFieldModule,
    MatSelectModule,
    TranslateModule,
    AppBadgeComponent,
    IvapFormFieldDirective,
  ],
  template: `
    <div class="ivap-m3-native ivap-page-stack">
      <div>
        <h3 class="text-lg font-medium text-primary m-0">{{ 'DATA_EXPORTS.TITLE' | translate }}</h3>
        <p class="text-sm text-secondary m-0">{{ 'DATA_EXPORTS.SUBTITLE' | translate }}</p>
      </div>

      <form
        [formGroup]="exportForm"
        (ngSubmit)="requestExport()"
        class="flex flex-wrap gap-3 items-end ivap-filter-toolbar max-w-3xl"
      >
        <mat-form-field ivapField="toolbar" appearance="outline" subscriptSizing="dynamic" class="flex-1 min-w-[160px]">
          <mat-label>{{ 'ENTERPRISE.EXPORT_TYPE' | translate }}</mat-label>
          <mat-select formControlName="export_type">
            <mat-option value="events">{{ 'ENTERPRISE.EXPORT_TYPE_EVENTS' | translate }}</mat-option>
            <mat-option value="users">{{ 'ENTERPRISE.EXPORT_TYPE_USERS' | translate }}</mat-option>
            <mat-option value="gdpr_full">{{ 'ENTERPRISE.EXPORT_TYPE_GDPR' | translate }}</mat-option>
          </mat-select>
        </mat-form-field>
        @if (exportTypeSupportsEventFilter(exportForm.controls.export_type.value)) {
          <mat-form-field ivapField="toolbar" appearance="outline" subscriptSizing="dynamic" class="flex-1 min-w-[160px]">
            <mat-label>{{ 'ENTERPRISE.EXPORT_FILTER_STATUS' | translate }}</mat-label>
            <mat-select formControlName="filter_status">
              <mat-option value="">{{ 'ENTERPRISE.EXPORT_FILTER_ALL' | translate }}</mat-option>
              @for (s of eventStatusOptions; track s) {
                <mat-option [value]="s">{{ ('EVENT_STATUS.' + s) | translate }}</mat-option>
              }
            </mat-select>
          </mat-form-field>
        }
        <button mat-flat-button color="primary" type="submit" [disabled]="exportForm.invalid || creating()">
          <mat-icon>add_task</mat-icon>
          {{ 'DATA_EXPORTS.NEW' | translate }}
        </button>
      </form>

      <div class="rounded-xl overflow-hidden ivap-panel">
        <table mat-table [dataSource]="jobs()" class="w-full">
          <ng-container matColumnDef="id">
            <th mat-header-cell *matHeaderCellDef>
              {{ 'DATA_EXPORTS.COL_ID' | translate }}
            </th>
            <td mat-cell *matCellDef="let j" class="font-mono text-xs">{{ j.id | slice: 0 : 8 }}</td>
          </ng-container>
          <ng-container matColumnDef="type">
            <th mat-header-cell *matHeaderCellDef>
              {{ 'DATA_EXPORTS.COL_TYPE' | translate }}
            </th>
            <td mat-cell *matCellDef="let j" class="text-xs">{{ j.export_type }}</td>
          </ng-container>
          <ng-container matColumnDef="filter">
            <th mat-header-cell *matHeaderCellDef>
              {{ 'ENTERPRISE.EXPORT_FILTER' | translate }}
            </th>
            <td mat-cell *matCellDef="let j" class="text-xs">
              @if (filterSummary(j.filter); as fs) {
                @if (j.filter?.['status']) {
                  {{ ('EVENT_STATUS.' + fs) | translate }}
                } @else {
                  <span class="font-mono">{{ fs }}</span>
                }
              } @else {
                <span style="color: var(--text-muted);">{{ 'ENTERPRISE.EXPORT_FILTER_ALL' | translate }}</span>
              }
            </td>
          </ng-container>
          <ng-container matColumnDef="status">
            <th mat-header-cell *matHeaderCellDef>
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
            <th mat-header-cell *matHeaderCellDef>
              {{ 'DATA_EXPORTS.COL_REQUESTED' | translate }}
            </th>
            <td mat-cell *matCellDef="let j" class="text-xs">{{ j.created_at | date: 'medium' }}</td>
          </ng-container>
          <ng-container matColumnDef="actions">
            <th mat-header-cell *matHeaderCellDef class="text-right">
              {{ 'COMMON.ACTIONS' | translate }}
            </th>
            <td mat-cell *matCellDef="let j" class="text-right">
              @if (j.status === 'completed' && j.file_path) {
                <a
                  mat-stroked-button
                  class="!min-h-8 !text-xs"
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
  private fb = inject(FormBuilder);
  private enterpriseService = inject(EnterpriseFeaturesService);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);

  columns = ['id', 'type', 'filter', 'status', 'created_at', 'actions'];
  jobs = signal<DataExportJobResponse[]>([]);
  creating = signal(false);

  readonly eventStatusOptions = EXPORT_EVENT_STATUS_OPTIONS;
  readonly exportTypeSupportsEventFilter = exportTypeSupportsEventFilter;
  readonly filterSummary = formatExportFilterSummary;

  exportForm = this.fb.nonNullable.group({
    export_type: ['gdpr_full', Validators.required],
    filter_status: ['' as string],
  });

  ngOnInit(): void {
    this.loadJobs();
    this.exportForm.controls.export_type.valueChanges.subscribe(() => {
      if (!exportTypeSupportsEventFilter(this.exportForm.controls.export_type.value)) {
        this.exportForm.patchValue({ filter_status: '' });
      }
    });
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
    if (this.exportForm.invalid) return;
    this.creating.set(true);
    const raw = this.exportForm.getRawValue();
    const filter = buildDataExportFilter(raw.export_type, raw.filter_status);
    this.enterpriseService.createDataExportJob(raw.export_type, filter ?? undefined).subscribe({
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
