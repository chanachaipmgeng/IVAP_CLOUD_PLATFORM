import {
  Directive,
  HostBinding,
  HostListener,
  input,
  output,
  signal,
} from '@angular/core';
import {
  allowFileDrop,
  filterFilesByAccept,
  isDragLeaveHost,
} from '../../core/utils/file-drop';

/**
 * Enables drag-and-drop file selection on any element (use with class ``file-drop-zone``).
 */
@Directive({
  selector: '[appFileDropZone]',
  standalone: true,
  host: {
    class: 'file-drop-zone-host',
  },
})
export class FileDropZoneDirective {
  readonly accept = input('');
  readonly multiple = input(false);
  readonly dropDisabled = input(false);

  readonly filesDropped = output<File[]>();

  readonly dragOver = signal(false);

  @HostBinding('class.is-drag-over')
  get dragOverClass(): boolean {
    return this.dragOver();
  }

  @HostListener('dragover', ['$event'])
  onDragOver(event: DragEvent): void {
    if (this.dropDisabled()) return;
    allowFileDrop(event);
    this.dragOver.set(true);
  }

  @HostListener('dragleave', ['$event'])
  onDragLeave(event: DragEvent): void {
    if (!isDragLeaveHost(event)) return;
    this.dragOver.set(false);
  }

  @HostListener('drop', ['$event'])
  onDrop(event: DragEvent): void {
    if (this.dropDisabled()) return;
    allowFileDrop(event);
    this.dragOver.set(false);
    const raw = Array.from(event.dataTransfer?.files ?? []);
    if (raw.length === 0) return;

    const files = this.accept()
      ? filterFilesByAccept(raw, this.accept(), this.multiple())
      : this.multiple()
        ? raw
        : raw.slice(0, 1);

    if (files.length > 0) {
      this.filesDropped.emit(files);
    }
  }
}
