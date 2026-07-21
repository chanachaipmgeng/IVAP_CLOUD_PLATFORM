import { Component, DestroyRef, inject, OnDestroy, OnInit, signal, ViewChild } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MAT_DIALOG_DATA, MatDialog, MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatSlideToggleModule } from '@angular/material/slide-toggle';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { ToastrService } from 'ngx-toastr';
import { of } from 'rxjs';
import { catchError, switchMap } from 'rxjs/operators';
import { browserIngestPath, parseBrowserFeedId } from '@app/core/utils/browser-feed';
import { resolveApiMediaUrl } from '@app/core/utils/api-media-url';
import { CameraService } from '@app/core/services/camera.service';
import { LocationService } from '@app/core/services/location.service';
import { TokenService } from '@app/core/services/token.service';
import { CameraProtocol, CameraResponse, LocationResponse } from '@app/core/models';
import { CameraStreamPreviewComponent } from '@app/shared/components/camera-stream-preview/camera-stream-preview.component';
import { AuthService } from '@app/core/services/auth.service';
import { ConfirmDialogComponent } from '@app/shared/components/confirm-dialog/confirm-dialog.component';
import { APP_M3_DIALOG_DEFAULTS } from '@app/core/dialog/app-dialog-defaults';
import { FileDropZoneDirective } from '@app/shared/directives/file-drop-zone.directive';
import { IvapFormFieldDirective } from '@app/shared/components/ivap-form-field/ivap-form-field.directive';

@Component({
  selector: 'app-camera-dialog',
  standalone: true,
  host: { class: 'ivap-m3-native block' },
  imports: [
    ReactiveFormsModule,
    MatDialogModule,
    MatFormFieldModule,
    MatInputModule,
    MatSelectModule,
    MatButtonModule,
    MatIconModule,
    MatSlideToggleModule,
    MatProgressSpinnerModule,
    TranslateModule,
    CameraStreamPreviewComponent,
    FileDropZoneDirective,
    IvapFormFieldDirective,
  ],
  template: `
    <h2 mat-dialog-title style="color: var(--text-primary);">{{ data ? ('COMMON.EDIT' | translate) : ('COMMON.ADD' | translate) }} {{ 'CAMERAS.TITLE' | translate }}</h2>
    <mat-dialog-content>
      <form [formGroup]="form" class="flex flex-col gap-4 mt-2">
        <span class="block text-xs font-semibold uppercase tracking-wider" style="color: var(--text-secondary);">Camera Name</span>
        <mat-form-field ivapField="form" subscriptSizing="dynamic" appearance="outline"><input matInput formControlName="name" placeholder="Front Gate Cam"></mat-form-field>

        <span class="block text-xs font-semibold uppercase tracking-wider" style="color: var(--text-secondary);">Protocol</span>
        <mat-form-field ivapField="form" subscriptSizing="dynamic" appearance="outline">
          <mat-select formControlName="protocol">
            <mat-option value="rtsp">RTSP</mat-option>
            <mat-option value="rtmp">RTMP</mat-option>
            <mat-option value="http">HTTP / HLS</mat-option>
            <mat-option value="gb28181">GB28181</mat-option>
            <mat-option value="file">File (uploaded VOD)</mat-option>
            <mat-option value="browser">{{ 'CAMERAS.PROTOCOL_BROWSER' | translate }}</mat-option>
          </mat-select>
        </mat-form-field>

        @if (form.get('protocol')?.value === 'browser') {
          <p class="text-xs rounded-lg p-3 border border-cyan-900/30 m-0" style="color: var(--text-muted);">
            {{ 'CAMERAS.BROWSER_STREAM_HINT' | translate }}
          </p>
          @if (browserFeedId()) {
            <button mat-stroked-button type="button" class="!rounded-lg self-start" (click)="copyIngestLink()">
              <mat-icon class="align-middle !text-lg">content_copy</mat-icon>
              {{ 'CAMERAS.COPY_INGEST_LINK' | translate }}
            </button>
          }
        }

        <span class="block text-xs font-semibold uppercase tracking-wider" style="color: var(--text-secondary);">
          {{ 'CAMERAS.STREAM_URL' | translate }}
          @if (form.get('protocol')?.value === 'browser') {
            <span class="font-normal normal-case" style="color: var(--text-muted);"> — {{ 'CAMERAS.STREAM_URL_OPTIONAL_BROWSER' | translate }}</span>
          }
        </span>
        <mat-form-field ivapField="form" subscriptSizing="dynamic" appearance="outline">
          <input matInput formControlName="stream_url"
                 [placeholder]="streamUrlPlaceholder()">
          @if (form.get('protocol')?.value === 'browser') {
            <mat-hint>{{ 'CAMERAS.STREAM_URL_HINT_BROWSER' | translate }}</mat-hint>
          }
          @if (form.get('stream_url')?.errors?.['browserStreamUrl']) {
            <mat-error>{{ 'CAMERAS.STREAM_URL_ERROR_BROWSER' | translate }}</mat-error>
          }
        </mat-form-field>

        @if (form.get('protocol')?.value === 'http') {
          <mat-slide-toggle formControlName="force_hls" class="mb-2" color="primary">
            Force HLS Mode (hls.js)
          </mat-slide-toggle>
        }

        <span class="block text-xs font-semibold uppercase tracking-wider" style="color: var(--text-secondary);">Location</span>
        <mat-form-field ivapField="form" subscriptSizing="dynamic" appearance="outline">
          <mat-select formControlName="location_id" placeholder="Select location">
            <mat-option [value]="null">-- None --</mat-option>
            @for (loc of locations(); track loc.id) {
              <mat-option [value]="loc.id">{{ loc.name }}</mat-option>
            }
          </mat-select>
        </mat-form-field>

        <div class="grid grid-cols-2 gap-3">
          <span class="col-span-2 block text-xs font-semibold uppercase tracking-wider" style="color: var(--text-secondary);">E-Map position (%)</span>
          <mat-form-field ivapField="form" subscriptSizing="dynamic" appearance="outline">
            <mat-label>X %</mat-label>
            <input matInput type="number" formControlName="map_pos_x" min="0" max="100" step="0.5">
          </mat-form-field>
          <mat-form-field ivapField="form" subscriptSizing="dynamic" appearance="outline">
            <mat-label>Y %</mat-label>
            <input matInput type="number" formControlName="map_pos_y" min="0" max="100" step="0.5">
          </mat-form-field>
        </div>

        <span class="block text-xs font-semibold uppercase tracking-wider" style="color: var(--text-secondary);">Description</span>
        <mat-form-field ivapField="form" subscriptSizing="dynamic" appearance="outline"><textarea matInput formControlName="description" rows="2"></textarea></mat-form-field>

        <mat-form-field ivapField="form" subscriptSizing="dynamic" appearance="outline">
          <mat-label>{{ 'CAMERAS.EXTERNAL_ID' | translate }}</mat-label>
          <input matInput formControlName="external_id" [placeholder]="'CAMERAS.EXTERNAL_ID_HINT' | translate" />
        </mat-form-field>

        <mat-form-field ivapField="form" subscriptSizing="dynamic" appearance="outline">
          <mat-label>{{ 'CAMERAS.TAGS' | translate }}</mat-label>
          <input matInput formControlName="tags_text" [placeholder]="'CAMERAS.TAGS_HINT' | translate" />
        </mat-form-field>

        @if (data && canManageStreamCredentials() && supportsStreamCredentials()) {
          <div class="rounded-lg border p-4 space-y-3" style="border-color: var(--border-color);">
            <p class="text-xs font-semibold uppercase tracking-wider m-0" style="color: var(--text-secondary);">
              {{ 'CAMERAS.STREAM_CREDENTIALS_TITLE' | translate }}
            </p>
            <p class="text-[11px] m-0" style="color: var(--text-muted);">{{ 'CAMERAS.STREAM_CREDENTIALS_HINT' | translate }}</p>
            @if (credStatus()?.configured) {
              <p class="text-xs m-0" style="color: var(--accent-green);">
                {{ 'CAMERAS.STREAM_CREDENTIALS_CONFIGURED' | translate: { hint: credStatus()?.username_hint || '—' } }}
              </p>
            }
            <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <mat-form-field ivapField="form" subscriptSizing="dynamic" appearance="outline">
                <mat-label>{{ 'CAMERAS.STREAM_CRED_USERNAME' | translate }}</mat-label>
                <input matInput formControlName="cred_username" autocomplete="off" />
              </mat-form-field>
              <mat-form-field ivapField="form" subscriptSizing="dynamic" appearance="outline">
                <mat-label>{{ 'CAMERAS.STREAM_CRED_PASSWORD' | translate }}</mat-label>
                <input matInput type="password" formControlName="cred_password" autocomplete="new-password" />
              </mat-form-field>
            </div>
            <div class="flex flex-wrap gap-2">
              <button mat-stroked-button type="button" class="!rounded-lg" (click)="saveStreamCredentials()" [disabled]="credSaving()">
                {{ 'CAMERAS.STREAM_CRED_SAVE' | translate }}
              </button>
              @if (credStatus()?.configured) {
                <button mat-stroked-button type="button" class="!rounded-lg" style="color: var(--accent-red);" (click)="removeStreamCredentials()" [disabled]="credSaving()">
                  {{ 'CAMERAS.STREAM_CRED_REMOVE' | translate }}
                </button>
              }
            </div>
          </div>
        }

        <mat-slide-toggle formControlName="is_active" color="primary" class="mb-1">
          {{ 'CAMERAS.ENABLE_CAMERA' | translate }}
        </mat-slide-toggle>
        <p class="text-[11px] mt-0 mb-2 leading-relaxed" style="color: var(--text-muted);">
          {{ 'CAMERAS.ENABLE_CAMERA_HINT' | translate }}
        </p>

        @if (data) {
          <div
            class="file-drop-zone rounded-lg p-4 border-2 border-dashed border-cyan-900/30 text-xs space-y-2"
            style="color: var(--text-muted);"
            appFileDropZone
            accept=".mp4,.webm,.mov,video/mp4,video/webm,video/quicktime"
            [dropDisabled]="uploadingVod()"
            (filesDropped)="onVodFilesDropped($event)"
            role="button" tabindex="0" (click)="vodInput.click()" (keyup.enter)="vodInput.click()"
          >
            <p class="m-0 font-semibold" style="color: var(--text-secondary);">Universal camera (SRS)</p>
            <p class="m-0">Upload MP4 / WebM / MOV — saved on server volume readable by the worker; protocol switches to <code class="text-cyan-400">file</code>.</p>
            <p class="m-0 mt-2 text-center" style="color: var(--accent-cyan);">{{ 'COMMON.FILE_DROP_OR_CLICK' | translate }}</p>
            <input #vodInput type="file" accept=".mp4,.webm,.mov,video/mp4,video/webm,video/quicktime" class="hidden"
                   [disabled]="uploadingVod()" (change)="onVodFileSelected($event)" />
          </div>
        }
      </form>

      @if (previewProtocol() !== 'browser' || browserFeedId()) {
        <app-camera-stream-preview
          #streamPreview
          class="block mt-4"
          [streamUrl]="previewStream()"
          [protocol]="previewProtocol()"
          [companyId]="companyIdForPreview()"
          [cameraId]="data?.id"
          [forceHls]="form.get('force_hls')?.value ?? false"
          [autoStartPreview]="shouldAutoStartLivePreview()"
        />
      }

      <div class="mt-4 rounded-lg border border-dashed p-4 space-y-3" style="border-color: var(--border-color);">
        <div>
          <p class="text-xs font-semibold uppercase tracking-wider m-0" style="color: var(--text-secondary);">
            {{ 'CAMERAS.PREVIEW_IMAGE.TITLE' | translate }}
          </p>
          <p class="text-[11px] mt-1 mb-0 leading-relaxed" style="color: var(--text-muted);">
            {{ 'CAMERAS.PREVIEW_IMAGE.HINT' | translate }}
          </p>
        </div>
        <div class="aspect-video max-h-40 rounded-lg overflow-hidden bg-stream-stage flex items-center justify-center relative">
          @if (previewImageDisplay()) {
            <img
              [src]="previewImageDisplay()!"
              alt=""
              class="w-full h-full object-cover"
              [style.filter]="isSavedCameraOffline() ? 'blur(6px) brightness(0.45)' : null"
            />
            @if (isSavedCameraOffline()) {
              <div
                class="absolute inset-0 z-10 flex flex-col items-center justify-center gap-0.5 pointer-events-none"
                style="background: rgba(10, 14, 23, 0.42);"
              >
                <span class="icon-tile icon-tile--2xl" style="color: var(--text-muted);">
                  <mat-icon>videocam_off</mat-icon>
                </span>
                <span class="text-[9px] font-medium uppercase tracking-wider" style="color: var(--text-muted);">
                  {{ 'CAMERAS.STATUS_OFFLINE' | translate }}
                </span>
              </div>
            }
          } @else {
            <div class="text-center px-4">
              <span class="icon-tile icon-tile--xl block mx-auto mb-1" style="color: var(--text-muted);">
                <mat-icon>photo_camera</mat-icon>
              </span>
              <p class="text-[10px] m-0" style="color: var(--text-muted);">{{ 'CAMERAS.NO_PREVIEW_IMAGE' | translate }}</p>
            </div>
          }
        </div>
        <div class="flex flex-wrap gap-2">
          <button
            mat-stroked-button
            type="button"
            class="!rounded-lg"
            (click)="captureFromLivePreview()"
            [disabled]="capturingSnapshot() || saving() || !canCaptureFromPreview()"
          >
              @if (capturingSnapshot()) {
                <mat-spinner diameter="18" class="inline-block mr-1 align-middle"></mat-spinner>
              } @else {
                <mat-icon class="!text-lg mr-1 align-middle">photo_camera</mat-icon>
              }
              {{ 'CAMERAS.PREVIEW_IMAGE.CAPTURE' | translate }}
          </button>
          <button mat-stroked-button type="button" class="!rounded-lg" (click)="previewImageInput.click()" [disabled]="saving()">
            <mat-icon class="!text-lg mr-1 align-middle">upload</mat-icon>
            {{ 'CAMERAS.PREVIEW_IMAGE.UPLOAD' | translate }}
          </button>
          @if (previewImageDisplay() || pendingPreviewBlob()) {
            <button mat-stroked-button type="button" class="!rounded-lg" style="color: var(--text-muted);" (click)="clearPreviewImage()" [disabled]="saving()">
              {{ 'CAMERAS.PREVIEW_IMAGE.CLEAR' | translate }}
            </button>
          }
        </div>
        <input
          #previewImageInput
          type="file"
          accept="image/jpeg,image/png,image/webp"
          class="hidden"
          (change)="onPreviewImageFileSelected($event)"
        />
      </div>
    </mat-dialog-content>
    <mat-dialog-actions align="end">
      <button mat-stroked-button mat-dialog-close>{{ 'COMMON.CANCEL' | translate }}</button>
      <button mat-flat-button color="primary" (click)="save()" [disabled]="form.invalid || saving()" class="!rounded-xl">
        {{ saving() ? ('COMMON.LOADING' | translate) : ('COMMON.SAVE' | translate) }}
      </button>
    </mat-dialog-actions>
  `,
})
export class CameraDialogComponent implements OnInit, OnDestroy {
  private fb = inject(FormBuilder);
  private destroyRef = inject(DestroyRef);
  private dialogRef = inject(MatDialogRef<CameraDialogComponent>);
  private cameraService = inject(CameraService);
  private locationService = inject(LocationService);
  private tokenService = inject(TokenService);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);
  private authService = inject(AuthService);
  private dialog = inject(MatDialog);
  data: CameraResponse | null = inject(MAT_DIALOG_DATA);
  saving = signal(false);
  credSaving = signal(false);
  credStatus = signal<{ configured: boolean; username_hint?: string | null } | null>(null);
  canManageStreamCredentials = signal(false);
  uploadingVod = signal(false);
  capturingSnapshot = signal(false);
  locations = signal<LocationResponse[]>([]);
  previewStream = signal('');
  previewProtocol = signal('rtsp');
  /** Blob รอ upload หลัง save (กล้องใหม่) หรือก่อน save */
  pendingPreviewBlob = signal<Blob | null>(null);
  /** object URL สำหรับแสดง pending หรือรูปจาก server */
  previewImageDisplay = signal<string | null>(
    resolveApiMediaUrl(this.data?.preview_image_url ?? null),
  );
  private previewObjectUrl: string | null = null;

  @ViewChild('streamPreview') streamPreview?: CameraStreamPreviewComponent;

  form = this.fb.nonNullable.group({
    name: [this.data?.name ?? '', Validators.required],
    stream_url: [this.data?.stream_url ?? ''],
    protocol: [this.data?.protocol ?? 'rtsp'],
    location_id: [this.data?.location_id ?? null],
    description: [this.data?.description ?? ''],
    map_pos_x: [this.data?.map_pos_x ?? null],
    map_pos_y: [this.data?.map_pos_y ?? null],
    force_hls: [this.data?.force_hls ?? false],
    is_active: [this.data?.is_active ?? true],
    external_id: [this.data?.external_id ?? ''],
    tags_text: [this.formatTagsForInput(this.data?.tags)],
    cred_username: [''],
    cred_password: [''],
  });

  ngOnInit(): void {
    this.authService.getMe().subscribe({
      next: (user) => {
        this.canManageStreamCredentials.set(
          user.role === 'company_admin' || user.role === 'superadmin',
        );
      },
    });
    if (this.data?.id) {
      this.loadStreamCredentialStatus();
    }
    this.locationService.list().subscribe({
      next: (locs: LocationResponse[]) => this.locations.set(locs),
    });
    let lastProtocol = this.form.get('protocol')?.value ?? 'rtsp';
    const syncPreviewInputs = (): void => {
      const v = this.form.getRawValue();
      this.previewStream.set(v.stream_url);
      this.previewProtocol.set(v.protocol);
    };
    this.syncStreamUrlState();
    syncPreviewInputs();
    this.form.valueChanges.pipe(takeUntilDestroyed(this.destroyRef)).subscribe(() => {
      const v = this.form.getRawValue();
      if (v.protocol === 'browser' && lastProtocol !== 'browser') {
        this.form.patchValue({ stream_url: '' }, { emitEvent: false });
      }
      if (v.protocol === 'browser' && lastProtocol !== 'browser') {
        this.streamPreview?.stop();
      } else if (v.protocol !== 'browser' && lastProtocol === 'browser') {
        this.streamPreview?.stop();
      }
      lastProtocol = this.form.getRawValue().protocol;
      this.syncStreamUrlState();
      syncPreviewInputs();
    });
  }

  /** Browser: auto-start ingest เมื่อมี feed id — RTSP: ให้ผู้ใช้กดทดสอบเอง */
  shouldAutoStartLivePreview(): boolean {
    if (this.previewProtocol() === 'browser') {
      return !!this.browserFeedId();
    }
    return false;
  }

  /** เปิดปุ่มจับภาพเมื่อมี preview panel (browser ต้องมี feed id แล้ว) */
  canCaptureFromPreview(): boolean {
    if (this.previewProtocol() === 'browser') {
      return !!this.browserFeedId();
    }
    return this.previewProtocol() !== 'browser';
  }

  isSavedCameraOffline(): boolean {
    return this.data != null && !this.data.is_active;
  }

  /** UUID from ``browser://`` when editing a browser camera. */
  browserFeedId(): string | null {
    return parseBrowserFeedId(this.form.getRawValue().stream_url);
  }

  streamUrlPlaceholder(): string {
    const p = this.form.get('protocol')?.value;
    if (p === 'browser') {
      return this.data ? 'browser://…' : '';
    }
    return 'rtsp://192.168.1.100:554/stream1';
  }

  /**
   * Browser / webcam cameras: stream_url is assigned by the API after save.
   * For new cameras, disable the field so Material does not keep a stale "required" state.
   */
  private syncStreamUrlState(): void {
    const su = this.form.get('stream_url');
    const p = this.form.get('protocol')?.value;
    const isNewBrowser = p === 'browser' && !this.data;
    if (p === 'browser') {
      su?.clearValidators();
      su?.setErrors(null);
      if (isNewBrowser) {
        su?.setValue('', { emitEvent: false });
        su?.disable({ emitEvent: false });
      } else {
        su?.enable({ emitEvent: false });
      }
    } else {
      su?.enable({ emitEvent: false });
      su?.setValidators([Validators.required]);
    }
    su?.updateValueAndValidity({ emitEvent: false });
    if (p === 'browser') {
      const raw = (this.form.getRawValue().stream_url ?? '').toString().trim();
      if (raw && parseBrowserFeedId(raw) === null) {
        su?.setErrors({ browserStreamUrl: true });
      }
    }
  }

  copyIngestLink(): void {
    const id = this.browserFeedId();
    if (!id || typeof globalThis.location === 'undefined') return;
    const url = `${globalThis.location.origin}${browserIngestPath(id)}`;
    void navigator.clipboard.writeText(url).then(() => {
      this.toastr.success(
        this.translate.instant('CAMERAS.INGEST_LINK_COPIED'),
        this.translate.instant('CAMERAS.TITLE'),
      );
    });
  }

  ngOnDestroy(): void {
    this.streamPreview?.stop();
    this.revokePreviewObjectUrl();
  }

  private revokePreviewObjectUrl(): void {
    if (this.previewObjectUrl) {
      URL.revokeObjectURL(this.previewObjectUrl);
      this.previewObjectUrl = null;
    }
  }

  private setPreviewBlobDisplay(blob: Blob): void {
    this.revokePreviewObjectUrl();
    this.pendingPreviewBlob.set(blob);
    this.previewObjectUrl = URL.createObjectURL(blob);
    this.previewImageDisplay.set(this.previewObjectUrl);
  }

  async captureFromLivePreview(): Promise<void> {
    this.capturingSnapshot.set(true);
    try {
      const blob = await this.streamPreview?.capturePreviewFrame();
      if (!blob) {
        this.toastr.warning(
          this.translate.instant('CAMERAS.PREVIEW_IMAGE.CAPTURE_FAIL'),
          this.translate.instant('CAMERAS.TITLE'),
        );
        return;
      }
      const cameraId = this.data?.id;
      const companyId = this.companyIdForPreview();
      if (cameraId) {
        this.cameraService.uploadPreviewImage(cameraId, blob, companyId).subscribe({
          next: (cam) => {
            this.pendingPreviewBlob.set(null);
            this.revokePreviewObjectUrl();
            this.previewImageDisplay.set(resolveApiMediaUrl(cam.preview_image_url));
            this.toastr.success(
              this.translate.instant('CAMERAS.PREVIEW_IMAGE.SAVED'),
              this.translate.instant('TOAST.SUCCESS'),
            );
          },
          error: (err: { error?: { detail?: string } }) => {
            this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR'));
          },
        });
      } else {
        this.setPreviewBlobDisplay(blob);
        this.toastr.success(
          this.translate.instant('CAMERAS.PREVIEW_IMAGE.PENDING_SAVE'),
          this.translate.instant('CAMERAS.TITLE'),
        );
      }
    } finally {
      this.capturingSnapshot.set(false);
    }
  }

  onPreviewImageFileSelected(event: Event): void {
    const input = event.target as HTMLInputElement;
    const file = input.files?.[0];
    input.value = '';
    if (!file || !file.type.startsWith('image/')) return;
    void this.applyPreviewImageFile(file);
  }

  private applyPreviewImageFile(file: File): void {
    const cameraId = this.data?.id;
    const companyId = this.companyIdForPreview();
    if (cameraId) {
      this.cameraService.uploadPreviewImage(cameraId, file, companyId, file.name).subscribe({
        next: (cam) => {
          this.pendingPreviewBlob.set(null);
          this.revokePreviewObjectUrl();
          this.previewImageDisplay.set(resolveApiMediaUrl(cam.preview_image_url));
          this.toastr.success(
            this.translate.instant('CAMERAS.PREVIEW_IMAGE.SAVED'),
            this.translate.instant('TOAST.SUCCESS'),
          );
        },
        error: (err: { error?: { detail?: string } }) => {
          this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR'));
        },
      });
    } else {
      this.setPreviewBlobDisplay(file);
    }
  }

  clearPreviewImage(): void {
    this.pendingPreviewBlob.set(null);
    this.revokePreviewObjectUrl();
    this.previewImageDisplay.set(resolveApiMediaUrl(this.data?.preview_image_url ?? null));
  }

  onVodFilesDropped(files: File[]): void {
    const file = files[0];
    if (file) this.uploadVodFile(file);
  }

  onVodFileSelected(event: Event): void {
    const input = event.target as HTMLInputElement;
    const file = input.files?.[0];
    input.value = '';
    if (file) this.uploadVodFile(file);
  }

  private uploadVodFile(file: File): void {
    if (!this.data) return;
    this.uploadingVod.set(true);
    this.cameraService.uploadStreamFile(this.data.id, file, this.companyIdForPreview()).subscribe({
      next: (cam: CameraResponse) => {
        this.form.patchValue({ stream_url: cam.stream_url, protocol: cam.protocol as CameraProtocol });
        this.previewStream.set(cam.stream_url);
        this.previewProtocol.set(cam.protocol);
        this.uploadingVod.set(false);
        this.toastr.success(this.translate.instant('TOAST.VIDEO_UPLOADED'), this.translate.instant('TOAST.CAMERA_TITLE'));
      },
      error: (err: { error?: { detail?: string } }) => {
        this.uploadingVod.set(false);
        this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR'), this.translate.instant('TOAST.ERROR'));
      },
    });
  }

  companyIdForPreview(): string | undefined {
    return this.data?.company_id ?? this.tokenService.getCompanyId() ?? undefined;
  }

  supportsStreamCredentials(): boolean {
    const p = (this.form.getRawValue().protocol || '').toLowerCase();
    return ['rtsp', 'rtmp', 'http', 'gb28181'].includes(p);
  }

  private formatTagsForInput(tags: CameraResponse['tags']): string {
    if (!tags) return '';
    if (Array.isArray(tags)) return tags.map(String).join(', ');
    if (typeof tags === 'object') return Object.keys(tags).join(', ');
    return String(tags);
  }

  private parseTagsInput(raw: string): string[] | null {
    const parts = raw.split(',').map((s) => s.trim()).filter(Boolean);
    return parts.length ? parts : null;
  }

  loadStreamCredentialStatus(): void {
    if (!this.data?.id) return;
    this.cameraService.getStreamCredentialStatus(this.data.id, this.companyIdForPreview()).subscribe({
      next: (st) => this.credStatus.set(st),
    });
  }

  saveStreamCredentials(): void {
    if (!this.data?.id) return;
    const v = this.form.getRawValue();
    if (!v.cred_username?.trim() && !v.cred_password?.trim()) {
      this.toastr.warning(this.translate.instant('CAMERAS.STREAM_CRED_REQUIRED'));
      return;
    }
    this.credSaving.set(true);
    this.cameraService
      .upsertStreamCredentials(
        this.data.id,
        { username: v.cred_username || null, password: v.cred_password || null },
        this.companyIdForPreview(),
      )
      .subscribe({
        next: (st) => {
          this.credStatus.set(st);
          this.credSaving.set(false);
          this.form.patchValue({ cred_password: '' });
          this.toastr.success(this.translate.instant('CAMERAS.STREAM_CRED_SAVED'));
        },
        error: (err) => {
          this.credSaving.set(false);
          this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR'));
        },
      });
  }

  removeStreamCredentials(): void {
    if (!this.data?.id) return;
    this.dialog
      .open(ConfirmDialogComponent, {
        ...APP_M3_DIALOG_DEFAULTS,
        data: {
          title: this.translate.instant('CAMERAS.STREAM_CRED_REMOVE'),
          message: this.translate.instant('CAMERAS.STREAM_CRED_REMOVE_CONFIRM'),
          confirmText: this.translate.instant('COMMON.DELETE'),
          color: 'warn',
        },
      })
      .afterClosed()
      .subscribe((ok) => {
        if (!ok) return;
        this.credSaving.set(true);
        this.cameraService.deleteStreamCredentials(this.data!.id, this.companyIdForPreview()).subscribe({
          next: () => {
            this.credStatus.set({ configured: false });
            this.credSaving.set(false);
            this.form.patchValue({ cred_username: '', cred_password: '' });
            this.toastr.success(this.translate.instant('CAMERAS.STREAM_CRED_REMOVED'));
          },
          error: (err) => {
            this.credSaving.set(false);
            this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR'));
          },
        });
      });
  }

  save(): void {
    if (this.form.invalid) return;
    this.saving.set(true);
    const raw = this.form.getRawValue();
    const companyId = this.data?.company_id ?? this.tokenService.getCompanyId() ?? '';

    const mapX =
      raw.map_pos_x === null || raw.map_pos_x === undefined
        ? undefined
        : Number(raw.map_pos_x);
    const mapY =
      raw.map_pos_y === null || raw.map_pos_y === undefined
        ? undefined
        : Number(raw.map_pos_y);
    const obs = this.data
      ? this.cameraService.update(this.data.id, {
          name: raw.name, stream_url: raw.stream_url, protocol: raw.protocol as CameraProtocol,
          location_id: raw.location_id ?? undefined, description: raw.description,
          map_pos_x: mapX !== undefined && !Number.isNaN(mapX) ? mapX : null,
          map_pos_y: mapY !== undefined && !Number.isNaN(mapY) ? mapY : null,
          force_hls: raw.force_hls,
          is_active: raw.is_active,
          external_id: raw.external_id?.trim() || null,
          tags: this.parseTagsInput(raw.tags_text ?? ''),
        })
      : this.cameraService.create({
          name: raw.name, stream_url: raw.stream_url, protocol: raw.protocol as CameraProtocol,
          company_id: companyId, location_id: raw.location_id ?? undefined, description: raw.description,
          ...(mapX !== undefined && !Number.isNaN(mapX) ? { map_pos_x: mapX } : {}),
          ...(mapY !== undefined && !Number.isNaN(mapY) ? { map_pos_y: mapY } : {}),
          force_hls: raw.force_hls,
          is_active: raw.is_active,
          external_id: raw.external_id?.trim() || null,
          tags: this.parseTagsInput(raw.tags_text ?? ''),
        });

    obs.pipe(
      switchMap((result: CameraResponse) => {
        const blob = this.pendingPreviewBlob();
        if (!blob) return of(result);
        const cid = result.company_id ?? companyId;
        return this.cameraService.uploadPreviewImage(result.id, blob, cid || undefined).pipe(
          switchMap((cam) => of(cam)),
          catchError((err: { error?: { detail?: string } }) => {
            this.toastr.warning(
              err.error?.detail || this.translate.instant('CAMERAS.PREVIEW_IMAGE.UPLOAD_AFTER_SAVE_FAIL'),
              this.translate.instant('TOAST.ERROR'),
            );
            return of(result);
          }),
        );
      }),
    ).subscribe({
      next: (result: CameraResponse) => {
        this.streamPreview?.stop();
        this.pendingPreviewBlob.set(null);
        if (result.protocol === 'browser') {
          const fid = parseBrowserFeedId(result.stream_url);
          if (fid && typeof globalThis.location !== 'undefined') {
            const url = `${globalThis.location.origin}${browserIngestPath(fid)}`;
            void navigator.clipboard.writeText(url).then(() => {
              this.toastr.success(
                this.translate.instant('CAMERAS.INGEST_LINK_COPIED'),
                this.translate.instant('CAMERAS.TITLE'),
              );
            });
          }
        }
        this.toastr.success(this.translate.instant('TOAST.CAMERA_SAVED'), this.translate.instant('TOAST.SUCCESS'));
        if ((result.pipelines_stopped ?? 0) > 0) {
          this.toastr.info(
            this.translate.instant('CAMERAS.PIPELINES_STOPPED_ON_SAVE', {
              count: result.pipelines_stopped,
            }),
            this.translate.instant('CAMERAS.TITLE'),
          );
        }
        this.dialogRef.close(result);
      },
      error: (err: { error?: { detail?: string } }) => {
        this.saving.set(false);
        this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR'), this.translate.instant('TOAST.ERROR'));
      },
    });
  }
}
