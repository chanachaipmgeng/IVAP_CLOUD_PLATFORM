import { Component, inject } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatDialogModule, MAT_DIALOG_DATA, MatDialogRef } from '@angular/material/dialog';
import { MatIconModule } from '@angular/material/icon';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { ToastrService } from 'ngx-toastr';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { ApiKeyCreated } from '../../core/services/api-key.service';
import { IvapFormFieldDirective } from '../../shared/components/ivap-form-field/ivap-form-field.directive';

@Component({
  selector: 'app-api-key-created-dialog',
  standalone: true,
  host: { class: 'ivap-m3-native block' },
  imports: [
    MatDialogModule,
    MatButtonModule,
    MatIconModule,
    MatFormFieldModule,
    MatInputModule,
    TranslateModule,
    IvapFormFieldDirective,
  ],
  template: `
    <h2 mat-dialog-title class="flex items-center gap-2">
      <mat-icon style="color: var(--accent-green);">vpn_key</mat-icon>
      {{ 'SETTINGS.API_KEY_CREATED' | translate }}
    </h2>
    <mat-dialog-content>
      <p class="text-sm mb-3" style="color: var(--text-muted);">
        {{ 'SETTINGS.API_KEY_COPY_HINT' | translate }}
      </p>
      <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic" class="w-full">
        <textarea matInput readonly rows="3" class="font-mono text-xs">{{ data.raw_key }}</textarea>
      </mat-form-field>
    </mat-dialog-content>
    <mat-dialog-actions align="end">
      <button mat-stroked-button (click)="copy()">
        <mat-icon class="mr-1 !text-base">content_copy</mat-icon>
        {{ 'COMMON.COPY' | translate }}
      </button>
      <button mat-flat-button color="primary" (click)="dialogRef.close()">
        {{ 'COMMON.DONE' | translate }}
      </button>
    </mat-dialog-actions>
  `,
})
export class ApiKeyCreatedDialogComponent {
  dialogRef = inject(MatDialogRef<ApiKeyCreatedDialogComponent>);
  data: ApiKeyCreated = inject(MAT_DIALOG_DATA);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);

  copy(): void {
    void navigator.clipboard.writeText(this.data.raw_key).then(
      () => this.toastr.success(this.translate.instant('SETTINGS.API_KEY_COPIED'), this.translate.instant('SETTINGS.API_KEYS_TITLE')),
      () => this.toastr.error(this.translate.instant('TOAST.ERROR'), this.translate.instant('TOAST.ERROR')),
    );
  }
}
