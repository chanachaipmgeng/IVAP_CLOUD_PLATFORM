import { Component, inject } from '@angular/core';
import { MAT_DIALOG_DATA, MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatChipsModule } from '@angular/material/chips';
import { JsonPipe } from '@angular/common';
import { Router } from '@angular/router';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { AlgorithmDefinition } from '../../core/models';
import { JsonSchemaFormComponent } from '../../shared/components/json-schema-form/json-schema-form.component';

@Component({
  selector: 'app-algorithm-detail-dialog',
  standalone: true,
  imports: [
    MatDialogModule,
    MatButtonModule,
    MatIconModule,
    MatChipsModule,
    JsonPipe,
    TranslateModule,
    JsonSchemaFormComponent,
  ],
  template: `
    <div class="p-2">
      <div class="flex items-center gap-4 mb-4">
        <div class="w-14 h-14 rounded-xl flex items-center justify-center" style="background: rgba(139, 92, 246, 0.15);">
          <mat-icon style="color: var(--accent-purple); font-size: 28px; width: 28px; height: 28px;">{{ data.icon || 'psychology' }}</mat-icon>
        </div>
        <div>
          <h2 class="text-lg font-bold" style="color: var(--text-primary);">{{ data.name }}</h2>
          <div class="flex items-center gap-2 mt-1">
            <span class="px-2 py-0.5 rounded text-[10px] font-mono" style="background: var(--bg-input); color: var(--accent-cyan);">{{ data.code }}</span>
            <span class="px-2 py-0.5 rounded text-[10px]" style="background: rgba(139,92,246,0.1); color: var(--accent-purple);">{{ data.model_type }}</span>
          </div>
        </div>
      </div>

      <mat-dialog-content>
        <div class="space-y-4">
          <div>
            <p class="text-xs uppercase tracking-wider mb-1" style="color: var(--text-muted);">Description</p>
            <p class="text-sm" style="color: var(--text-secondary);">{{ data.description }}</p>
          </div>

          @if (data.supported_events?.length) {
            <div>
              <p class="text-xs uppercase tracking-wider mb-2" style="color: var(--text-muted);">Supported Events</p>
              <div class="flex flex-wrap gap-1">
                @for (evt of data.supported_events; track evt) {
                  <span class="px-2 py-1 rounded-full text-[10px]" style="background: rgba(245,158,11,0.1); color: var(--accent-orange); border: 1px solid rgba(245,158,11,0.2);">{{ evt }}</span>
                }
              </div>
            </div>
          }

          @if (data.config_schema) {
            <div>
              <p class="text-xs uppercase tracking-wider mb-2" style="color: var(--text-muted);">
                {{ 'JSON_SCHEMA_FORM.PREVIEW' | translate }}
              </p>
              <div class="p-3 rounded-lg cyber-border" style="background: rgba(0,0,0,0.25); border-color: rgba(6,182,212,0.15);">
                <app-json-schema-form
                  [schema]="data.config_schema"
                  [value]="data.default_config ?? {}"
                />
              </div>
            </div>
          } @else if (data.default_config) {
            <div>
              <p class="text-xs uppercase tracking-wider mb-2" style="color: var(--text-muted);">Default Configuration</p>
              <pre class="text-xs font-mono p-3 rounded-lg overflow-auto" style="background: var(--bg-input); color: var(--text-secondary);">{{ data.default_config | json }}</pre>
            </div>
          }

          @if (data.default_weights) {
            <div class="flex items-center gap-2">
              <mat-icon style="color: var(--text-muted); font-size: 16px; width: 16px; height: 16px;">folder</mat-icon>
              <span class="text-xs font-mono" style="color: var(--text-muted);">{{ data.default_weights }}</span>
            </div>
          }
        </div>
      </mat-dialog-content>

      <mat-dialog-actions align="end" class="mt-4 !gap-2">
        <button mat-button mat-dialog-close style="color: var(--text-muted);">{{ 'COMMON.CLOSE' | translate }}</button>
        <button
          mat-flat-button
          class="!rounded-xl"
          (click)="applyToPipeline()"
          style="background: linear-gradient(135deg, var(--accent-cyan), var(--accent-blue)) !important; color: white !important;"
        >
          <mat-icon class="mr-1">play_arrow</mat-icon>
          {{ 'ALGORITHMS.APPLY_TO_PIPELINE' | translate }}
        </button>
      </mat-dialog-actions>
    </div>
  `,
})
export class AlgorithmDetailDialogComponent {
  data: AlgorithmDefinition = inject(MAT_DIALOG_DATA);
  private dialogRef = inject(MatDialogRef<AlgorithmDetailDialogComponent>);
  private router = inject(Router);

  /**
   * Phase 2.5 — Deep-link to ``/app/pipelines?prefill_algorithm=<code>``.
   * ``pipeline-list`` watches the query param and opens ``PipelineDialog``
   * with the cascade row pre-seeded for this algorithm.
   */
  applyToPipeline(): void {
    void this.router.navigate(['/app/pipelines'], {
      queryParams: { prefill_algorithm: this.data.code },
    });
    this.dialogRef.close();
  }
}
