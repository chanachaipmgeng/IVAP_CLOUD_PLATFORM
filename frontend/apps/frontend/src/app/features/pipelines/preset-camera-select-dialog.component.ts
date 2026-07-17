import { Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatDialogModule, MAT_DIALOG_DATA, MatDialogRef } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { MatIconModule } from '@angular/material/icon';
import { TranslateModule } from '@ngx-translate/core';
import { CameraResponse } from '@app/core/models';
import { IvapFormFieldDirective } from '@app/shared/components/ivap-form-field/ivap-form-field.directive';

export interface PresetCameraSelectDialogData {
  presetName: string;
  cameras: CameraResponse[];
}

export interface PresetCameraSelectDialogResult {
  cameraId: string;
  name: string | null;
}

@Component({
  selector: 'app-preset-camera-select-dialog',
  standalone: true,
  host: { class: 'ivap-m3-native block' },
  imports: [
    MatDialogModule,
    MatButtonModule,
    MatFormFieldModule,
    MatInputModule,
    MatSelectModule,
    MatIconModule,
    FormsModule,
    TranslateModule,
    IvapFormFieldDirective,
  ],
  template: `
    <h2 mat-dialog-title>{{ 'PIPELINES.PRESET_SELECT_CAMERA_TITLE' | translate }}</h2>
    <mat-dialog-content class="!min-w-[min(100vw-2rem,420px)]">
      <p class="text-sm mb-4" style="color: var(--text-muted);">
        {{ 'PIPELINES.PRESET_SELECT_CAMERA_HINT' | translate: { name: data.presetName } }}
      </p>

      <mat-form-field ivapField="form" class="w-full" subscriptSizing="dynamic">
        <mat-label>{{ 'PIPELINES.PRESET_SELECT_CAMERA_SEARCH' | translate }}</mat-label>
        <mat-icon matPrefix class="!text-lg" style="color: var(--text-muted);">search</mat-icon>
        <input
          matInput
          type="search"
          [placeholder]="'PIPELINES.PRESET_SELECT_CAMERA_SEARCH_PH' | translate"
          [ngModel]="searchQuery()"
          (ngModelChange)="searchQuery.set($event)"
        />
      </mat-form-field>

      <mat-form-field ivapField="form" class="w-full" subscriptSizing="dynamic">
        <mat-label>{{ 'PIPELINES.PRESET_SELECT_CAMERA_LABEL' | translate }}</mat-label>
        <mat-select [(ngModel)]="selectedCameraId">
          <mat-option value="">{{ 'PIPELINES.PRESET_SELECT_CAMERA_PH' | translate }}</mat-option>
          @for (cam of filteredCameras(); track cam.id) {
            <mat-option [value]="cam.id" [disabled]="!cam.is_active">
              <span class="flex flex-col gap-0.5 py-0.5">
                <span class="flex items-center gap-2">
                  <span>{{ cam.name }}</span>
                  <span
                    class="text-[10px] font-mono px-1.5 py-0.5 rounded"
                    style="background: var(--bg-input); color: var(--accent-cyan);"
                  >{{ cam.protocol }}</span>
                  @if (!cam.is_active) {
                    <span class="text-[10px]" style="color: var(--accent-orange);">
                      {{ 'PIPELINES.PRESET_CAMERA_INACTIVE' | translate }}
                    </span>
                  }
                </span>
                @if (cam.connectivity_status === 'online' || cam.connectivity_status === 'offline') {
                  <span
                    class="text-[10px]"
                    [style.color]="cam.connectivity_status === 'online' ? 'var(--accent-green)' : 'var(--text-muted)'"
                  >
                    {{ cam.connectivity_status === 'online'
                      ? ('CAMERAS.STATUS_ONLINE' | translate)
                      : ('CAMERAS.STATUS_OFFLINE' | translate) }}
                  </span>
                }
              </span>
            </mat-option>
          }
        </mat-select>
      </mat-form-field>

      <mat-form-field ivapField="form" class="w-full" subscriptSizing="dynamic">
        <mat-label>{{ 'PIPELINES.PRESET_SELECT_NAME_LABEL' | translate }}</mat-label>
        <input
          matInput
          [(ngModel)]="pipelineName"
          [placeholder]="'PIPELINES.PRESET_SELECT_NAME_PH' | translate"
        />
      </mat-form-field>
    </mat-dialog-content>
    <mat-dialog-actions align="end">
      <button mat-stroked-button type="button" (click)="dialogRef.close(null)">
        {{ 'COMMON.CANCEL' | translate }}
      </button>
      <button mat-flat-button color="primary" type="button" [disabled]="!selectedCameraId" (click)="confirm()">
        {{ 'COMMON.CONFIRM' | translate }}
      </button>
    </mat-dialog-actions>
  `,
})
export class PresetCameraSelectDialogComponent {
  data: PresetCameraSelectDialogData = inject(MAT_DIALOG_DATA);
  dialogRef = inject(MatDialogRef<PresetCameraSelectDialogComponent, PresetCameraSelectDialogResult | null>);

  selectedCameraId = '';
  pipelineName = '';
  searchQuery = signal('');

  filteredCameras = computed(() => {
    const q = this.searchQuery().trim().toLowerCase();
    if (!q) return this.data.cameras;
    return this.data.cameras.filter(
      (cam) =>
        cam.name.toLowerCase().includes(q) ||
        (cam.protocol ?? '').toLowerCase().includes(q),
    );
  });

  confirm(): void {
    if (!this.selectedCameraId) return;
    this.dialogRef.close({
      cameraId: this.selectedCameraId,
      name: this.pipelineName.trim() || null,
    });
  }
}
