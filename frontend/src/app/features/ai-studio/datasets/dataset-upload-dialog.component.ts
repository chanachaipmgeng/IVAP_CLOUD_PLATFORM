import { Component, inject, signal } from '@angular/core';
import { MAT_DIALOG_DATA, MatDialogRef, MatDialogModule } from '@angular/material/dialog';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { ToastrService } from 'ngx-toastr';
import { AIStudioService } from '../../../core/services/ai-studio.service';
import { DatasetResponse } from '../../../core/models';
import { FileDropZoneDirective } from '../../../shared/directives/file-drop-zone.directive';

@Component({
  selector: 'app-dataset-upload-dialog',
  standalone: true,
  imports: [MatDialogModule, MatButtonModule, MatIconModule, MatProgressBarModule, TranslateModule, FileDropZoneDirective],
  template: `
    <h2 mat-dialog-title style="color: var(--text-primary);">{{ 'AI_STUDIO.IMG_TITLE' | translate: { name: data.name } }}</h2>
    <mat-dialog-content>
      <div
        class="file-drop-zone border-2 border-dashed rounded-xl p-8 text-center cursor-pointer transition-colors mt-2"
        style="border-color: var(--border-color);"
        appFileDropZone
        accept="image/*"
        [multiple]="true"
        [dropDisabled]="uploading()"
        (filesDropped)="onFilesDropped($event)"
        (click)="fileInput.click()"
      >
        <span class="icon-tile icon-tile--4xl block mx-auto mb-2" style="color: var(--text-muted);"><mat-icon>add_photo_alternate</mat-icon></span>
        <p class="text-sm" style="color: var(--text-muted);">{{ 'AI_STUDIO.IMG_DROP' | translate }}</p>
        <p class="text-xs mt-1" style="color: var(--text-muted);">{{ 'AI_STUDIO.IMG_SELECTED' | translate: { count: selectedFiles().length } }}</p>
        <input #fileInput type="file" accept="image/*" multiple class="hidden" (change)="onFilesSelected($event)" />
      </div>
      @if (uploading()) {
        <mat-progress-bar mode="indeterminate" class="mt-4"></mat-progress-bar>
      }
    </mat-dialog-content>
    <mat-dialog-actions align="end">
      <button mat-button mat-dialog-close style="color: var(--text-muted);">{{ 'COMMON.CANCEL' | translate }}</button>
      <button mat-flat-button [disabled]="uploading() || selectedFiles().length === 0" (click)="upload()"
              style="background: linear-gradient(135deg, var(--accent-cyan), var(--accent-blue)) !important; color: white !important;">
        {{ uploading() ? ('AI_STUDIO.IMG_UPLOADING' | translate) : ('AI_STUDIO.IMG_UPLOAD' | translate: { count: selectedFiles().length }) }}
      </button>
    </mat-dialog-actions>
  `,
})
export class DatasetUploadDialogComponent {
  private studioService = inject(AIStudioService);
  private dialogRef = inject(MatDialogRef<DatasetUploadDialogComponent>);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);
  data: DatasetResponse = inject(MAT_DIALOG_DATA);

  selectedFiles = signal<File[]>([]);
  uploading = signal(false);

  onFilesSelected(event: Event): void {
    const input = event.target as HTMLInputElement;
    if (input.files) {
      this.selectedFiles.set(Array.from(input.files));
      input.value = '';
    }
  }

  onFilesDropped(files: File[]): void {
    if (files.length === 0) {
      this.toastr.warning(this.translate.instant('AI_STUDIO.DATASET_DROP_IMAGES_ONLY'));
      return;
    }
    this.selectedFiles.set(files);
  }

  upload(): void {
    this.uploading.set(true);
    this.studioService.uploadImages(this.data.id, this.selectedFiles()).subscribe({
      next: (res) => {
        this.toastr.success(this.translate.instant('AI_STUDIO.IMG_TOAST_OK', { count: res.uploaded }));
        this.dialogRef.close(true);
      },
      error: (err) => {
        this.uploading.set(false);
        this.toastr.error(err.error?.detail || this.translate.instant('COMMON.ERROR'));
      },
    });
  }
}
