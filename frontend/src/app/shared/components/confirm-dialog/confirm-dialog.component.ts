import { Component, inject } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatDialogModule, MAT_DIALOG_DATA, MatDialogRef } from '@angular/material/dialog';
import { MatIconModule } from '@angular/material/icon';
import { TranslateModule, TranslateService } from '@ngx-translate/core';

export interface ConfirmDialogData {
  title: string;
  message: string;
  confirmText?: string;
  cancelText?: string;
  color?: 'warn' | 'primary' | 'accent';
  icon?: string;
  /** Optional translate keys — preferred over raw `confirmText`/`cancelText`. */
  confirmKey?: string;
  cancelKey?: string;
}

@Component({
  selector: 'app-confirm-dialog',
  standalone: true,
  host: {
    class: 'ivap-m3-native block',
  },
  imports: [MatDialogModule, MatButtonModule, MatIconModule, TranslateModule],
  template: `
    <h2 mat-dialog-title class="flex items-center gap-2">
      @if (data.icon) {
        <mat-icon [class]="iconClass">{{ data.icon }}</mat-icon>
      }
      {{ data.title }}
    </h2>
    <mat-dialog-content>
      <p class="text-secondary whitespace-pre-line">{{ data.message }}</p>
    </mat-dialog-content>
    <mat-dialog-actions align="end">
      <button mat-stroked-button (click)="dialogRef.close(false)">
        {{ cancelLabel }}
      </button>
      <button mat-flat-button [color]="data.color || 'warn'" (click)="dialogRef.close(true)">
        {{ confirmLabel }}
      </button>
    </mat-dialog-actions>
  `,
})
export class ConfirmDialogComponent {
  data: ConfirmDialogData = inject(MAT_DIALOG_DATA);
  dialogRef = inject(MatDialogRef<ConfirmDialogComponent>);
  private translate = inject(TranslateService);

  get iconClass(): string {
    const map = { warn: 'text-red', primary: 'text-cyan', accent: 'text-purple' };
    return map[this.data.color || 'warn'];
  }

  get cancelLabel(): string {
    if (this.data.cancelKey) return this.translate.instant(this.data.cancelKey);
    return this.data.cancelText || this.translate.instant('COMMON.CANCEL');
  }

  get confirmLabel(): string {
    if (this.data.confirmKey) return this.translate.instant(this.data.confirmKey);
    return this.data.confirmText || this.translate.instant('COMMON.CONFIRM');
  }
}
