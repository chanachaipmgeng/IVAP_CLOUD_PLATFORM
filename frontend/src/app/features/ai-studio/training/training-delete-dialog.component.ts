import { Component, inject } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatCheckboxModule } from '@angular/material/checkbox';
import { MAT_DIALOG_DATA, MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { TranslateModule } from '@ngx-translate/core';

export interface TrainingDeleteDialogData {
  jobLabel: string;
  hasWeights: boolean;
}

export interface TrainingDeleteDialogResult {
  deleteArtifacts: boolean;
  deleteWeights: boolean;
}

@Component({
  selector: 'app-training-delete-dialog',
  standalone: true,
  host: { class: 'ivap-m3-native block' },
  imports: [FormsModule, MatDialogModule, MatButtonModule, MatCheckboxModule, TranslateModule],
  template: `
    <h2 mat-dialog-title style="color: var(--text-primary);">
      {{ 'AI_STUDIO.DELETE_JOB_TITLE' | translate }}
    </h2>
    <mat-dialog-content class="!min-w-[min(100%,360px)]">
      <p class="text-sm leading-relaxed m-0 mb-4" style="color: var(--text-muted);">
        {{ 'AI_STUDIO.DELETE_JOB_MSG' | translate: { label: data.jobLabel } }}
      </p>
      <mat-checkbox [(ngModel)]="deleteArtifacts" color="primary" class="block mb-2">
        {{ 'AI_STUDIO.DELETE_JOB_ARTIFACTS' | translate }}
      </mat-checkbox>
      @if (data.hasWeights) {
        <mat-checkbox [(ngModel)]="deleteWeights" color="primary" class="block">
          {{ 'AI_STUDIO.DELETE_JOB_WEIGHTS' | translate }}
        </mat-checkbox>
        <p class="text-xs mt-2 m-0" style="color: var(--text-muted);">
          {{ 'AI_STUDIO.DELETE_JOB_WEIGHTS_HINT' | translate }}
        </p>
      }
    </mat-dialog-content>
    <mat-dialog-actions align="end" class="gap-2">
      <button mat-stroked-button mat-dialog-close style="color: var(--text-muted);">
        {{ 'COMMON.CANCEL' | translate }}
      </button>
      <button mat-flat-button color="warn" (click)="confirm()">
        {{ 'AI_STUDIO.DELETE_JOB_CONFIRM' | translate }}
      </button>
    </mat-dialog-actions>
  `,
})
export class TrainingDeleteDialogComponent {
  data: TrainingDeleteDialogData = inject(MAT_DIALOG_DATA);
  private ref = inject(MatDialogRef<TrainingDeleteDialogComponent, TrainingDeleteDialogResult | undefined>);

  deleteArtifacts = true;
  deleteWeights = false;

  confirm(): void {
    this.ref.close({
      deleteArtifacts: this.deleteArtifacts,
      deleteWeights: this.deleteWeights,
    });
  }
}
