import { AfterViewInit, Component, inject, ViewChild } from '@angular/core';
import { take } from 'rxjs/operators';
import { MAT_DIALOG_DATA, MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { MatButtonModule } from '@angular/material/button';
import { CameraResponse } from '@app/core/models';
import { CameraStreamPreviewComponent } from '@app/shared/components/camera-stream-preview/camera-stream-preview.component';
import { TranslateModule } from '@ngx-translate/core';

@Component({
  selector: 'app-camera-preview-dialog',
  standalone: true,
  host: { class: 'ivap-m3-native block' },
  imports: [MatDialogModule, MatButtonModule, CameraStreamPreviewComponent, TranslateModule],
  template: `
    <h2 mat-dialog-title style="color: var(--text-primary);">{{ 'CAMERAS.PREVIEW_TITLE' | translate: { name: data.name } }}</h2>
    <mat-dialog-content class="!max-h-[85vh]">
      <p class="text-[11px] font-mono truncate mb-3 px-0.5" style="color: var(--accent-purple);">{{ data.stream_url }}</p>
      <app-camera-stream-preview
        #preview
        [streamUrl]="data.stream_url"
        [protocol]="data.protocol"
        [companyId]="data.company_id"
        [cameraId]="data.id"
        [autoStartPreview]="true"
        [sectionTitle]="'CAMERAS.TEST_FROM_LIST' | translate"
      />
    </mat-dialog-content>
    <mat-dialog-actions align="end">
      <button mat-stroked-button mat-dialog-close style="color: var(--text-muted);">{{ 'COMMON.CLOSE' | translate }}</button>
    </mat-dialog-actions>
  `,
})
export class CameraPreviewDialogComponent implements AfterViewInit {
  data = inject<CameraResponse>(MAT_DIALOG_DATA);
  private dialogRef = inject(MatDialogRef<CameraPreviewDialogComponent>);

  @ViewChild('preview') previewPanel?: CameraStreamPreviewComponent;

  ngAfterViewInit(): void {
    this.dialogRef
      .beforeClosed()
      .pipe(take(1))
      .subscribe(() => this.previewPanel?.stop());
  }
}
