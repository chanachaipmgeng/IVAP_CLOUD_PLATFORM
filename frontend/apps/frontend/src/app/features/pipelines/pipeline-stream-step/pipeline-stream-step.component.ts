import { ChangeDetectionStrategy, Component, inject, input, output } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormGroup, ReactiveFormsModule } from '@angular/forms';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatSliderModule } from '@angular/material/slider';
import { MatStepperModule } from '@angular/material/stepper';
import { MatDialog } from '@angular/material/dialog';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { ToastrService } from 'ngx-toastr';
import { AIModelResponse, CameraResponse, PipelineResponse } from '@app/core/models';
import { CameraService } from '@app/core/services/camera.service';
import { APP_M3_DIALOG_DEFAULTS } from '@app/core/dialog/app-dialog-defaults';
import { IvapFormFieldDirective } from '@app/shared/components/ivap-form-field/ivap-form-field.directive';
import { CameraDialogComponent } from '@app/shared/components/camera-dialog/camera-dialog.component';

@Component({
  selector: 'app-pipeline-stream-step',
  standalone: true,
  host: { class: 'block' },
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    CommonModule,
    ReactiveFormsModule,
    MatFormFieldModule,
    MatInputModule,
    MatSelectModule,
    MatButtonModule,
    MatIconModule,
    MatSliderModule,
    IvapFormFieldDirective,
    TranslateModule,
    MatStepperModule,
  ],
  templateUrl: './pipeline-stream-step.component.html',
})
export class PipelineStreamStepComponent {
  pipelineData = input<PipelineResponse | null>(null);
  streamGroup = input.required<FormGroup>();
  cameras = input<CameraResponse[]>([]);
  models = input<AIModelResponse[]>([]);
  defaultCompanyInferenceConfidence = input<number | null>(null);
  camerasRefresh = output<CameraResponse[]>();

  private dialog = inject(MatDialog);
  private cameraService = inject(CameraService);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);

  readonly formatConfidencePercent = (v: number): string =>
    `${Math.round((Number.isFinite(v) ? v : 0) * 100)}%`;

  selectedCamera(): CameraResponse | undefined {
    const camId = this.streamGroup().value.camera_id;
    return camId ? this.cameras().find((c) => c.id === camId) : undefined;
  }

  isBrowserCamera(): boolean {
    return this.selectedCamera()?.protocol === 'browser';
  }

  selectedCameraHasSnapshot(): boolean {
    return Boolean(this.selectedCamera()?.preview_image_url?.trim());
  }

  openSelectedCameraDialog(): void {
    const cam = this.selectedCamera();
    if (!cam) {
      this.toastr.warning(this.translate.instant('PIPELINES.DIALOG.ROI_NEED_CAMERA'));
      return;
    }
    this.dialog
      .open(CameraDialogComponent, { ...APP_M3_DIALOG_DEFAULTS, data: cam })
      .afterClosed()
      .subscribe((saved) => {
        if (!saved) return;
        this.cameraService.list().subscribe({
          next: (cams) => this.camerasRefresh.emit(cams),
        });
      });
  }
}
