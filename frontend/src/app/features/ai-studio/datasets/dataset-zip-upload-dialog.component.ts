import { Component, inject, signal } from '@angular/core';
import { MAT_DIALOG_DATA, MatDialogRef, MatDialogModule } from '@angular/material/dialog';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { ToastrService } from 'ngx-toastr';
import {
  DATASET_YOLO_ZIP_MAX_BYTES,
  DATASET_YOLO_ZIP_MAX_LABEL,
} from '../../../core/constants/ai-studio-upload';
import { isDatasetZipFile, validateZipSize } from '../../../core/utils/dataset-file-drop';
import { AIStudioService } from '../../../core/services/ai-studio.service';
import { DatasetResponse } from '../../../core/models';
import { FileDropZoneDirective } from '../../../shared/directives/file-drop-zone.directive';

@Component({
  selector: 'app-dataset-zip-upload-dialog',
  standalone: true,
  imports: [MatDialogModule, MatButtonModule, MatIconModule, MatProgressBarModule, TranslateModule, FileDropZoneDirective],
  template: `
    <h2 mat-dialog-title style="color: var(--text-primary);">{{ 'AI_STUDIO.ZIP_TITLE' | translate: { name: data.name } }}</h2>
    <mat-dialog-content>
      <p class="text-xs mb-3 leading-relaxed" style="color: var(--text-muted);">{{ 'AI_STUDIO.ZIP_HINT' | translate }}</p>
      <div
        class="file-drop-zone border-2 border-dashed rounded-xl p-6 sm:p-8 text-center cursor-pointer transition-colors"
        style="border-color: var(--border-color);"
        appFileDropZone
        accept=".zip,application/zip"
        [dropDisabled]="uploading()"
        (filesDropped)="onFilesDropped($event)"
        (click)="fileInput.click()"
        (keydown.enter)="fileInput.click()"
        tabindex="0"
        role="button"
        [attr.aria-label]="'AI_STUDIO.ZIP_DROP' | translate"
      >
        <span class="icon-tile icon-tile--4xl block mx-auto mb-2" style="color: var(--text-muted);"><mat-icon>folder_zip</mat-icon></span>
        <p class="text-sm" style="color: var(--text-muted);">{{ 'AI_STUDIO.ZIP_DROP' | translate }}</p>
        <p class="text-xs mt-1" style="color: var(--text-muted);">
          {{ 'AI_STUDIO.ZIP_MAX_SIZE' | translate: { max: maxZipLabel } }}
        </p>
        <p class="text-xs mt-1 font-mono break-all px-1" style="color: var(--text-secondary);">
          {{ selectedFile()?.name || ('AI_STUDIO.ZIP_FILE_NONE' | translate) }}
        </p>
        <input #fileInput type="file" accept=".zip,application/zip" class="hidden" (change)="onFileSelected($event)" />
      </div>
      @if (uploading()) {
        <mat-progress-bar mode="indeterminate" class="mt-4"></mat-progress-bar>
      }
    </mat-dialog-content>
    <mat-dialog-actions align="end" class="flex-wrap gap-2">
      <button mat-button mat-dialog-close style="color: var(--text-muted);">{{ 'COMMON.CANCEL' | translate }}</button>
      <button
        mat-flat-button
        [disabled]="uploading() || !selectedFile()"
        (click)="upload()"
        style="background: linear-gradient(135deg, var(--accent-purple), var(--accent-blue)) !important; color: white !important;"
      >
        {{ uploading() ? ('AI_STUDIO.ZIP_UPLOADING' | translate) : ('AI_STUDIO.ZIP_UPLOAD' | translate) }}
      </button>
    </mat-dialog-actions>
  `,
})
export class DatasetZipUploadDialogComponent {
  private studioService = inject(AIStudioService);
  private dialogRef = inject(MatDialogRef<DatasetZipUploadDialogComponent>);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);
  data: DatasetResponse = inject(MAT_DIALOG_DATA);

  readonly maxZipBytes = DATASET_YOLO_ZIP_MAX_BYTES;
  readonly maxZipLabel = DATASET_YOLO_ZIP_MAX_LABEL;

  selectedFile = signal<File | null>(null);
  uploading = signal(false);

  onFileSelected(event: Event): void {
    const input = event.target as HTMLInputElement;
    this.applyZipFile(input.files?.[0] ?? null);
    input.value = '';
  }

  onFilesDropped(files: File[]): void {
    this.applyZipFile(files[0] ?? null);
  }

  private applyZipFile(f: File | null): void {
    if (f && !isDatasetZipFile(f)) {
      this.toastr.warning(this.translate.instant('AI_STUDIO.ZIP_INVALID_EXT'));
      this.selectedFile.set(null);
      return;
    }
    if (f && !validateZipSize(f)) {
      this.toastr.warning(
        this.translate.instant('AI_STUDIO.ZIP_TOO_LARGE', { max: this.maxZipLabel }),
      );
      this.selectedFile.set(null);
      return;
    }
    this.selectedFile.set(f);
  }

  upload(): void {
    const file = this.selectedFile();
    if (!file) return;
    this.uploading.set(true);
    this.studioService.uploadYoloZip(this.data.id, file).subscribe({
      next: (res) => {
        this.toastr.success(
          this.translate.instant('AI_STUDIO.TOAST_ZIP_OK', {
            files: res.extracted_files,
            images: res.image_count,
          }),
        );
        this.dialogRef.close(true);
      },
      error: (err) => {
        this.uploading.set(false);
        this.toastr.error(err.error?.detail || this.translate.instant('COMMON.ERROR'));
      },
    });
  }
}
