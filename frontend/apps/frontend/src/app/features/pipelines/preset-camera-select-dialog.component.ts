import { Component, inject } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatDialogModule, MAT_DIALOG_DATA, MatDialogRef } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatSelectModule } from '@angular/material/select';
import { TranslateModule } from '@ngx-translate/core';
import { CameraResponse } from '../../core/models';

export interface PresetCameraSelectDialogData {
  presetName: string;
  cameras: CameraResponse[];
}

@Component({
  selector: 'app-preset-camera-select-dialog',
  standalone: true,
  host: { class: 'ivap-m3-native block' },
  imports: [MatDialogModule, MatButtonModule, MatFormFieldModule, MatSelectModule, FormsModule, TranslateModule],
  template: `
    <h2 mat-dialog-title>{{ 'PIPELINES.PRESET_SELECT_CAMERA_TITLE' | translate }}</h2>
    <mat-dialog-content>
      <p class="text-secondary mb-4">
        {{ 'PIPELINES.PRESET_SELECT_CAMERA_HINT' | translate: { name: data.presetName } }}
      </p>
      <mat-form-field class="w-full">
        <mat-label>{{ 'PIPELINES.PRESET_SELECT_CAMERA_LABEL' | translate }}</mat-label>
        <mat-select [(ngModel)]="selectedCameraId">
          <mat-option value="">{{ 'PIPELINES.PRESET_SELECT_CAMERA_PH' | translate }}</mat-option>
          @for (cam of data.cameras; track cam.id) {
            <mat-option [value]="cam.id">{{ cam.name }}</mat-option>
          }
        </mat-select>
      </mat-form-field>
    </mat-dialog-content>
    <mat-dialog-actions align="end">
      <button mat-stroked-button (click)="dialogRef.close(null)">
        {{ 'COMMON.CANCEL' | translate }}
      </button>
      <button mat-flat-button color="primary" [disabled]="!selectedCameraId" (click)="confirm()">
        {{ 'COMMON.CONFIRM' | translate }}
      </button>
    </mat-dialog-actions>
  `,
})
export class PresetCameraSelectDialogComponent {
  data: PresetCameraSelectDialogData = inject(MAT_DIALOG_DATA);
  dialogRef = inject(MatDialogRef<PresetCameraSelectDialogComponent>);
  selectedCameraId = '';

  confirm(): void {
    if (this.selectedCameraId) {
      this.dialogRef.close(this.selectedCameraId);
    }
  }
}
