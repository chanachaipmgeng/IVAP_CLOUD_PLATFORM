import { Component, input, output, signal } from '@angular/core';
import {
  allowFileDrop,
  filterFilesByAccept,
  isDragLeaveHost,
} from '../../../core/utils/file-drop';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { TranslateModule } from '@ngx-translate/core';

@Component({
  selector: 'app-file-upload',
  standalone: true,
  imports: [MatButtonModule, MatIconModule, MatProgressBarModule, TranslateModule],
  template: `
    <div
      class="file-drop-zone border-2 border-dashed border-border rounded-xl p-8 text-center transition-colors"
      [class.is-drag-over]="isDragging()"
      (dragover)="onDragOver($event)"
      (dragleave)="onDragLeave($event)"
      (drop)="onDrop($event)">

      <input
        #fileInput
        type="file"
        class="hidden"
        [accept]="accept()"
        [multiple]="multiple()"
        (change)="onFileSelected($event)" />

      @if (files().length === 0) {
        <span class="icon-tile icon-tile--2xl block mx-auto mb-2 text-muted">
          <mat-icon>cloud_upload</mat-icon>
        </span>
        <p class="text-secondary mb-1">{{ 'COMMON.DRAG_DROP_OR' | translate }}</p>
        <button mat-stroked-button color="primary" (click)="fileInput.click()">{{ 'COMMON.SELECT_FILE' | translate }}</button>
        @if (hint()) {
          <p class="text-xs text-muted mt-2">{{ hint() }}</p>
        }
      } @else {
        <div class="space-y-2 text-left">
          @for (f of files(); track f.name) {
            <div class="flex items-center gap-2 bg-surface-muted rounded-lg px-3 py-2">
              <mat-icon class="text-cyan !text-lg">insert_drive_file</mat-icon>
              <span class="flex-1 text-sm text-secondary truncate">{{ f.name }}</span>
              <span class="text-xs text-muted">{{ formatSize(f.size) }}</span>
              <button mat-icon-button (click)="removeFile(f)">
                <mat-icon class="!text-base text-secondary">close</mat-icon>
              </button>
            </div>
          }
        </div>
        <button mat-stroked-button class="mt-3" (click)="fileInput.click()">{{ 'COMMON.ADD_FILE' | translate }}</button>
      }
    </div>

    @if (uploading()) {
      <mat-progress-bar mode="indeterminate" class="mt-2"></mat-progress-bar>
    }
  `,
})
export class FileUploadComponent {
  readonly accept = input('image/*');
  readonly multiple = input(false);
  readonly hint = input('');
  readonly filesSelected = output<File[]>();

  files = signal<File[]>([]);
  isDragging = signal(false);
  uploading = signal(false);

  onDragOver(e: DragEvent): void {
    allowFileDrop(e);
    this.isDragging.set(true);
  }

  onDragLeave(e: DragEvent): void {
    if (!isDragLeaveHost(e)) return;
    this.isDragging.set(false);
  }

  onDrop(e: DragEvent): void {
    allowFileDrop(e);
    this.isDragging.set(false);
    const dropped = Array.from(e.dataTransfer?.files ?? []);
    const files = filterFilesByAccept(dropped, this.accept(), this.multiple());
    this.addFiles(files);
  }

  onFileSelected(e: Event): void {
    const input = e.target as HTMLInputElement;
    const files = filterFilesByAccept(Array.from(input.files ?? []), this.accept(), this.multiple());
    this.addFiles(files);
    input.value = '';
  }

  removeFile(file: File): void {
    this.files.update((list) => list.filter((f) => f !== file));
    this.filesSelected.emit(this.files());
  }

  formatSize(bytes: number): string {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1048576) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / 1048576).toFixed(1)} MB`;
  }

  private addFiles(newFiles: File[]): void {
    if (this.multiple()) {
      this.files.update((list) => [...list, ...newFiles]);
    } else {
      this.files.set(newFiles.slice(0, 1));
    }
    this.filesSelected.emit(this.files());
  }
}
