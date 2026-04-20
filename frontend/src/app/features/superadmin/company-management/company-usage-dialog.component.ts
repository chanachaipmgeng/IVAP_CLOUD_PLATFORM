import { CommonModule } from '@angular/common';
import { Component, OnInit, inject, signal } from '@angular/core';
import { MAT_DIALOG_DATA, MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { MatButtonModule } from '@angular/material/button';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { ToastrService } from 'ngx-toastr';
import { CompanyService } from '../../../core/services/company.service';
import { CompanyUsageStats } from '../../../core/models';

@Component({
  selector: 'app-company-usage-dialog',
  standalone: true,
  imports: [CommonModule, MatDialogModule, MatButtonModule, MatProgressSpinnerModule, TranslateModule],
  template: `
    <h2 mat-dialog-title style="color: var(--text-primary);">
      {{ 'SUPERADMIN.COMPANY_USAGE_TITLE' | translate }} — {{ data.companyName }}
    </h2>
    <mat-dialog-content class="!min-w-[280px] !max-w-md">
      @if (loading()) {
        <div class="flex justify-center py-8">
          <mat-progress-spinner diameter="40" mode="indeterminate" />
        </div>
      } @else if (stats()) {
        <div class="grid grid-cols-1 sm:grid-cols-3 gap-3 py-2">
          <div class="rounded-lg p-4 cyber-border" style="background: var(--bg-card);">
            <p class="text-[10px] font-semibold uppercase tracking-wider m-0" style="color: var(--text-muted);">
              {{ 'SUPERADMIN.USAGE_CAMERAS' | translate }}
            </p>
            <p class="text-2xl font-bold m-0 mt-1 tabular-nums" style="color: var(--accent-cyan);">
              {{ stats()!.camera_count | number }}
            </p>
          </div>
          <div class="rounded-lg p-4 cyber-border" style="background: var(--bg-card);">
            <p class="text-[10px] font-semibold uppercase tracking-wider m-0" style="color: var(--text-muted);">
              {{ 'SUPERADMIN.USAGE_PIPELINES' | translate }}
            </p>
            <p class="text-2xl font-bold m-0 mt-1 tabular-nums" style="color: var(--accent-purple);">
              {{ stats()!.pipeline_count | number }}
            </p>
          </div>
          <div class="rounded-lg p-4 cyber-border sm:col-span-1" style="background: var(--bg-card);">
            <p class="text-[10px] font-semibold uppercase tracking-wider m-0" style="color: var(--text-muted);">
              {{ 'SUPERADMIN.USAGE_EVENTS_30D' | translate }}
            </p>
            <p class="text-2xl font-bold m-0 mt-1 tabular-nums" style="color: var(--accent-green);">
              {{ stats()!.events_last_30d | number }}
            </p>
          </div>
        </div>
      }
    </mat-dialog-content>
    <mat-dialog-actions align="end">
      <button mat-button mat-dialog-close type="button" style="color: var(--text-muted);">
        {{ 'COMMON.CLOSE' | translate }}
      </button>
    </mat-dialog-actions>
  `,
})
export class CompanyUsageDialogComponent implements OnInit {
  private companyService = inject(CompanyService);
  private dialogRef = inject(MatDialogRef<CompanyUsageDialogComponent>);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);

  data = inject<{ companyId: string; companyName: string }>(MAT_DIALOG_DATA);

  loading = signal(true);
  stats = signal<CompanyUsageStats | null>(null);

  ngOnInit(): void {
    this.companyService.getUsage(this.data.companyId).subscribe({
      next: (s) => {
        this.stats.set(s);
        this.loading.set(false);
      },
      error: (err) => {
        this.loading.set(false);
        this.toastr.error(
          err.error?.detail || this.translate.instant('SUPERADMIN.USAGE_LOAD_ERR'),
          this.translate.instant('COMMON.ERROR'),
        );
        this.dialogRef.close();
      },
    });
  }
}
