import { Component, inject, signal } from '@angular/core';
import { MAT_DIALOG_DATA, MatDialogRef, MatDialogModule } from '@angular/material/dialog';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { ToastrService } from 'ngx-toastr';
import { AIStudioService } from '../../../core/services/ai-studio.service';
import { DatasetResponse } from '../../../core/models';

@Component({
  selector: 'app-dataset-upload-dialog',
  standalone: true,
  imports: [MatDialogModule, MatButtonModule, MatIconModule, MatProgressBarModule],
  template: `
    <h2 mat-dialog-title style="color: var(--text-primary);">Upload Images to "{{ data.name }}"</h2>
    <mat-dialog-content>
      <div class="border-2 border-dashed rounded-xl p-8 text-center cursor-pointer hover:border-cyan-500/50 transition-colors mt-2"
           style="border-color: var(--border-color);" (click)="fileInput.click()">
        <mat-icon class="!text-5xl !w-12 !h-12 mb-2" style="color: var(--text-muted);">add_photo_alternate</mat-icon>
        <p class="text-sm" style="color: var(--text-muted);">Click to select images (multiple)</p>
        <p class="text-xs mt-1" style="color: var(--text-muted);">{{ selectedFiles().length }} file(s) selected</p>
        <input #fileInput type="file" accept="image/*" multiple class="hidden" (change)="onFilesSelected($event)" />
      </div>
      @if (uploading()) {
        <mat-progress-bar mode="indeterminate" class="mt-4"></mat-progress-bar>
      }
    </mat-dialog-content>
    <mat-dialog-actions align="end">
      <button mat-button mat-dialog-close style="color: var(--text-muted);">Cancel</button>
      <button mat-flat-button [disabled]="uploading() || selectedFiles().length === 0" (click)="upload()"
              style="background: linear-gradient(135deg, var(--accent-cyan), var(--accent-blue)) !important; color: white !important;">
        {{ uploading() ? 'Uploading...' : 'Upload ' + selectedFiles().length + ' Images' }}
      </button>
    </mat-dialog-actions>
  `,
})
export class DatasetUploadDialogComponent {
  private studioService = inject(AIStudioService);
  private dialogRef = inject(MatDialogRef<DatasetUploadDialogComponent>);
  private toastr = inject(ToastrService);
  data: DatasetResponse = inject(MAT_DIALOG_DATA);

  selectedFiles = signal<File[]>([]);
  uploading = signal(false);

  onFilesSelected(event: Event): void {
    const input = event.target as HTMLInputElement;
    if (input.files) {
      this.selectedFiles.set(Array.from(input.files));
    }
  }

  upload(): void {
    this.uploading.set(true);
    this.studioService.uploadImages(this.data.id, this.selectedFiles()).subscribe({
      next: (res) => {
        this.toastr.success(`${res.uploaded} images uploaded`, 'Success');
        this.dialogRef.close(true);
      },
      error: (err) => { this.uploading.set(false); this.toastr.error(err.error?.detail || 'Upload failed', 'Error'); },
    });
  }
}
