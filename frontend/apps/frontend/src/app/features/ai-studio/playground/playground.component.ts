import { DatePipe, DecimalPipe } from '@angular/common';
import {
  Component,
  computed,
  inject,
  OnDestroy,
  OnInit,
  signal,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute } from '@angular/router';
import { toSignal } from '@angular/core/rxjs-interop';
import { map } from 'rxjs/operators';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatSelectModule } from '@angular/material/select';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { MatTabsModule, MatTabChangeEvent } from '@angular/material/tabs';
import { MatSliderModule } from '@angular/material/slider';
import { MatInputModule } from '@angular/material/input';
import { MatTooltipModule } from '@angular/material/tooltip';
import { MatButtonToggleModule } from '@angular/material/button-toggle';
import { MatDialog } from '@angular/material/dialog';
import { ToastrService } from 'ngx-toastr';
import { forkJoin, Observable, Subject, Subscription, interval } from 'rxjs';
import { WebcamImage, WebcamModule } from 'ngx-webcam';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { AIStudioService } from '@app/core/services/ai-studio.service';
import { AIModelService } from '@app/core/services/ai-model.service';
import { AuthService } from '@app/core/services/auth.service';
import { CameraService } from '@app/core/services/camera.service';
import { WebSocketService } from '@app/core/services/websocket.service';
import {
  AIModelResponse,
  BBoxAnnotation,
  CameraResponse,
  PlaygroundDetection,
  PlaygroundHistoryItem,
  PlaygroundMetricsPreview,
  PlaygroundModelPreview,
  PlaygroundResult,
  PlaygroundStatus,
} from '@app/core/models';
import { resolveApiMediaUrl } from '@app/core/utils/api-media-url';
import { APP_M3_DIALOG_DEFAULTS } from '@app/core/dialog/app-dialog-defaults';
import {
  SaveToDatasetDialogComponent,
  SaveToDatasetDialogData,
} from '@app/shared/components/save-to-dataset-dialog/save-to-dataset-dialog.component';
import { StatisticsCardComponent } from '@app/shared/components/statistics-card/statistics-card.component';
import { KpiGridComponent } from '@app/shared/components/kpi-grid/kpi-grid.component';
import { EmptyStateComponent } from '@app/shared/components/empty-state/empty-state.component';
import { FileDropZoneDirective } from '@app/shared/directives/file-drop-zone.directive';
import { AiStudioSectionHeaderComponent } from '@app/features/ai-studio/ai-studio-section-header.component';
import { IvapFormFieldDirective } from '@app/shared/components/ivap-form-field/ivap-form-field.directive';

type PlaygroundInputTab = 'image' | 'video' | 'webcam' | 'camera';

@Component({
  selector: 'app-playground',
  standalone: true,
  host: { class: 'ivap-m3-native block' },
  imports: [
    FormsModule,
    DecimalPipe,
    DatePipe,
    MatButtonModule,
    MatIconModule,
    MatSelectModule,
    MatFormFieldModule,
    MatProgressBarModule,
    MatTabsModule,
    MatSliderModule,
    MatTooltipModule,
    MatButtonToggleModule,
    WebcamModule,
    TranslateModule,
    StatisticsCardComponent,
    KpiGridComponent,
    MatInputModule,
    EmptyStateComponent,
    FileDropZoneDirective,
    AiStudioSectionHeaderComponent,
    IvapFormFieldDirective,
  ],
  templateUrl: './playground.component.html',
  styleUrl: './playground.component.scss',
})
export class PlaygroundComponent implements OnInit, OnDestroy {
  private studioService = inject(AIStudioService);
  private aiModelService = inject(AIModelService);
  private authService = inject(AuthService);
  private route = inject(ActivatedRoute);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);
  private dialog = inject(MatDialog);
  private cameraService = inject(CameraService);
  private websocket = inject(WebSocketService);

  private statusPoll?: Subscription;
  private previewWs?: Subscription;
  private previewStatusPoll?: Subscription;
  private detectTimer?: ReturnType<typeof setInterval>;
  private previewSessionId: string | null = null;
  private latestCameraBlob: Blob | null = null;
  private cameraInferBusy = false;
  private cameraPreviewUrl: string | null = null;

  inputTab = signal<PlaygroundInputTab>('image');
  selectedFile = signal<File | null>(null);
  previewUrl = signal<string | null>(null);
  algorithm = signal('yolov8');
  confidence = signal(0.5);
  modelPath = signal('');
  aiModels = signal<AIModelResponse[]>([]);
  loading = signal(false);
  result = signal<PlaygroundResult | null>(null);
  resultView = signal<'annotated' | 'compare'>('annotated');
  detectionFilter = signal('');
  status = signal<PlaygroundStatus | null>(null);
  history = signal<PlaygroundHistoryItem[]>([]);
  modelPreview = signal<PlaygroundModelPreview | null>(null);
  modelPreviewLoading = signal(false);

  cameras = signal<CameraResponse[]>([]);
  selectedCameraId = signal('');
  cameraPreviewUrlSignal = signal<string | null>(null);
  cameraPreviewError = signal<string | null>(null);
  cameraPreviewConnecting = signal(false);
  cameraDetecting = signal(false);

  webcamImage = signal<WebcamImage | null>(null);
  private webcamTrigger = new Subject<void>();
  webcamTrigger$: Observable<void> = this.webcamTrigger.asObservable();

  private queryCompanyId = toSignal(
    this.route.queryParamMap.pipe(map((m) => m.get('company_id')?.trim() || null)),
    { initialValue: this.route.snapshot.queryParamMap.get('company_id')?.trim() || null },
  );

  readonly confidencePercent = computed(() =>
    Math.round(this.confidence() * 100),
  );

  readonly workerOnline = computed(
    () => (this.status()?.inference_workers_online ?? 0) > 0,
  );

  readonly displayMetrics = computed((): PlaygroundMetricsPreview | null => {
    const fromResult = this.result()?.metrics_preview;
    if (fromResult && (fromResult.mAP50 != null || fromResult.mAP50_95 != null)) {
      return fromResult;
    }
    return this.modelPreview()?.metrics_preview ?? null;
  });

  readonly displayModelName = computed(() => {
    const fromResult = this.result()?.model_used?.name;
    if (fromResult) return fromResult;
    return (
      this.modelPreview()?.model_used?.name ??
      this.selectedModelLabel()
    );
  });

  readonly filteredModels = computed(() => {
    const algo = this.algorithm().toLowerCase();
    return this.aiModels().filter((m) => {
      if (!m.file_path || !m.is_active) return false;
      const t = (m.model_type ?? '').toLowerCase();
      if (algo === 'insightface') {
        return t.includes('insight') || t.includes('face');
      }
      return t.includes('yolo') || t === 'yolov8';
    });
  });

  readonly selectedModelClasses = computed(() => {
    const path = this.modelPath().trim();
    if (!path) return [] as string[];
    const model = this.aiModels().find((x) => x.file_path === path);
    if (model?.class_list?.length) return model.class_list;
    const classes = model?.config?.['classes'];
    return Array.isArray(classes) ? classes.map((name) => String(name)) : [];
  });

  readonly selectedModelLabel = computed(() => {
    const path = this.modelPath().trim();
    if (!path) {
      return this.algorithm() === 'insightface'
        ? 'buffalo_l (default)'
        : 'YOLOv8n (default)';
    }
    const m = this.aiModels().find((x) => x.file_path === path);
    return m ? `${m.name}` : path.split('/').pop() ?? path;
  });

  readonly fileMeta = computed(() => {
    const f = this.selectedFile();
    if (!f) return null;
    const mb = f.size / (1024 * 1024);
    return {
      name: f.name,
      sizeLabel: mb >= 1 ? `${mb.toFixed(1)} MB` : `${Math.round(f.size / 1024)} KB`,
      type: f.type || '—',
    };
  });

  readonly sortedDetections = computed(() => {
    const r = this.result();
    if (!r?.detections?.length) return [];
    const q = this.detectionFilter().trim().toLowerCase();
    const list = [...r.detections];
    list.sort((a, b) => (b.confidence ?? 0) - (a.confidence ?? 0));
    if (!q) return list;
    return list.filter((d) => {
      const label = String(d.label ?? '').toLowerCase();
      const user = String(d['matched_user'] ?? '').toLowerCase();
      return label.includes(q) || user.includes(q);
    });
  });

  readonly detectionStats = computed(() => {
    const list = this.result()?.detections ?? [];
    const faces = list.filter((d) =>
      String(d.label ?? '').toLowerCase().startsWith('face'),
    ).length;
    const known = list.filter((d) => d['matched_user']).length;
    return {
      total: list.length,
      faces,
      objects: list.length - faces,
      knownFaces: known,
    };
  });

  playgroundResultImageUrl(url: string | null | undefined): string | null {
    return resolveApiMediaUrl(url);
  }

  ngOnInit(): void {
    this.refreshAuxiliary();
    this.statusPoll = interval(15_000).subscribe(() => this.refreshStatus());

    this.authService.getMe().subscribe({
      next: (me) => {
        const cid = this.queryCompanyId() ?? me.company_id ?? undefined;
        this.cameraService.list(cid).subscribe({
          next: (rows) => this.cameras.set((rows ?? []).filter((c) => c.is_active)),
          error: () => this.cameras.set([]),
        });
        this.aiModelService.listForCompany(cid).subscribe({
          next: (m) => {
            this.aiModels.set(m ?? []);
            this.applyPlaygroundQueryParams();
            this.refreshModelPreview();
          },
          error: (err) => this.toastErr(err),
        });
      },
      error: (err) => this.toastErr(err),
    });
  }

  /** Pre-select weights when opened from ``/app/ai-models`` (Test model). */
  private applyPlaygroundQueryParams(): void {
    const qp = this.route.snapshot.queryParamMap;
    const algo = qp.get('algorithm')?.trim();
    const path = qp.get('model_path')?.trim();
    const modelId = qp.get('model_id')?.trim();
    if (algo === 'yolov8' || algo === 'insightface') {
      this.algorithm.set(algo);
    }
    if (path) {
      this.modelPath.set(path);
    } else if (modelId) {
      const m = this.aiModels().find((x) => x.id === modelId);
      if (m?.file_path) {
        this.modelPath.set(m.file_path);
      }
    }
  }

  ngOnDestroy(): void {
    this.statusPoll?.unsubscribe();
    this.stopCameraSession();
  }

  refreshAuxiliary(): void {
    forkJoin({
      status: this.studioService.getPlaygroundStatus(),
      history: this.studioService.getPlaygroundHistory(12),
    }).subscribe({
      next: ({ status, history }) => {
        this.status.set(status);
        this.history.set(history.items ?? []);
      },
      error: () => {
        /* non-blocking */
      },
    });
  }

  refreshStatus(): void {
    this.studioService.getPlaygroundStatus().subscribe({
      next: (s) => this.status.set(s),
      error: () => undefined,
    });
  }

  refreshModelPreview(): void {
    this.modelPreviewLoading.set(true);
    this.studioService
      .getPlaygroundModelPreview(this.algorithm(), this.modelPath() || null)
      .subscribe({
        next: (p) => {
          this.modelPreview.set(p);
          this.modelPreviewLoading.set(false);
        },
        error: () => {
          this.modelPreview.set(null);
          this.modelPreviewLoading.set(false);
        },
      });
  }

  onAlgorithmChange(code: string): void {
    this.algorithm.set(code);
    const path = this.modelPath();
    if (path && !this.filteredModels().some((m) => m.file_path === path)) {
      this.modelPath.set('');
    }
    this.refreshModelPreview();
  }

  onModelPathChange(path: string): void {
    this.modelPath.set(path);
    this.refreshModelPreview();
  }

  onTabChange(ev: MatTabChangeEvent): void {
    const tabs: PlaygroundInputTab[] = ['image', 'video', 'webcam', 'camera'];
    const next = tabs[ev.index] ?? 'image';
    if (this.inputTab() === 'camera' && next !== 'camera') {
      this.stopCameraSession();
    }
    this.inputTab.set(next);
    this.clearInput();
    if (next === 'camera' && this.selectedCameraId()) {
      this.onCameraSelected(this.selectedCameraId());
    }
  }

  onCameraSelected(cameraId: string): void {
    this.selectedCameraId.set(cameraId);
    this.stopCameraSession();
    const camera = this.cameras().find((c) => c.id === cameraId);
    if (!camera) return;
    this.startCameraPreview(camera);
  }

  startCameraDetection(): void {
    if (!this.latestCameraBlob) {
      this.toastr.warning(this.translate.instant('PLAYGROUND.CAMERA_NEED_FRAME'));
      return;
    }
    if (!this.workerOnline()) {
      this.toastr.warning(this.translate.instant('PLAYGROUND.WORKER_OFFLINE'));
      return;
    }
    this.cameraDetecting.set(true);
    this.queueCameraInference();
    this.detectTimer = setInterval(() => this.queueCameraInference(), 3000);
  }

  stopCameraDetection(): void {
    this.cameraDetecting.set(false);
    if (this.detectTimer) {
      clearInterval(this.detectTimer);
      this.detectTimer = undefined;
    }
  }

  clearInput(): void {
    const u = this.previewUrl();
    if (u?.startsWith('blob:')) {
      URL.revokeObjectURL(u);
    }
    this.selectedFile.set(null);
    this.previewUrl.set(null);
    this.webcamImage.set(null);
    this.result.set(null);
    this.detectionFilter.set('');
  }

  onImageFileSelected(event: Event): void {
    const input = event.target as HTMLInputElement;
    if (input.files?.[0]) {
      this.setFile(input.files[0]);
      input.value = '';
    }
  }

  onVideoFileSelected(event: Event): void {
    const input = event.target as HTMLInputElement;
    if (input.files?.[0]) {
      this.setFile(input.files[0]);
      input.value = '';
    }
  }

  onImageDropped(files: File[]): void {
    const file = files[0];
    if (!file) return;
    this.inputTab.set('image');
    this.setFile(file);
  }

  onVideoDropped(files: File[]): void {
    const file = files[0];
    if (!file) return;
    this.inputTab.set('video');
    this.setFile(file);
  }

  private setFile(file: File): void {
    const u = this.previewUrl();
    if (u?.startsWith('blob:')) {
      URL.revokeObjectURL(u);
    }
    this.selectedFile.set(file);
    this.previewUrl.set(URL.createObjectURL(file));
    this.result.set(null);
    this.detectionFilter.set('');
  }

  triggerWebcamCapture(): void {
    this.webcamTrigger.next();
  }

  onWebcamImageCaptured(image: WebcamImage): void {
    this.webcamImage.set(image);
    const blob = this.dataURItoBlob(image.imageAsDataUrl);
    const file = new File([blob], 'webcam-frame.jpg', { type: 'image/jpeg' });
    this.selectedFile.set(file);
    this.previewUrl.set(image.imageAsDataUrl);
    this.result.set(null);
    this.detectionFilter.set('');
  }

  runInference(): void {
    const file = this.selectedFile();
    if (!file) return;
    this.loading.set(true);
    this.result.set(null);
    const path = this.modelPath().trim();
    const useVideo =
      this.inputTab() === 'video' ||
      (file.type.startsWith('video/') && this.inputTab() !== 'webcam');
    const req = useVideo
      ? this.studioService.playgroundVideo(
          file,
          this.algorithm(),
          this.confidence(),
          path || null,
        )
      : this.studioService.playgroundImage(
          file,
          this.algorithm(),
          this.confidence(),
          path || null,
          this.inputTab() === 'webcam' ? 'webcam' : 'image',
        );
    req.subscribe({
      next: (res) => {
        this.result.set(res);
        this.loading.set(false);
        this.resultView.set('annotated');
        this.refreshAuxiliary();
      },
      error: (err) => {
        this.loading.set(false);
        this.toastErr(err);
      },
    });
  }

  formatMap50(value: number | null | undefined): string {
    if (value == null || Number.isNaN(value)) return '—';
    return `${(value * 100).toFixed(1)}%`;
  }

  inputMetaSummary(r: PlaygroundResult): string | null {
    const m = r.input_meta;
    if (!m) return null;
    const parts: string[] = [];
    if (m.width && m.height) {
      parts.push(`${m.width}×${m.height}`);
    }
    if (m.video_frame_count != null) {
      parts.push(
        this.translate.instant('PLAYGROUND.VIDEO_FRAMES', {
          used: m.video_frames_used ?? 1,
          total: m.video_frame_count,
        }),
      );
    }
    if (m.video_duration_sec != null) {
      parts.push(
        this.translate.instant('PLAYGROUND.VIDEO_DURATION', {
          sec: m.video_duration_sec,
        }),
      );
    }
    return parts.length ? parts.join(' · ') : null;
  }

  historySourceLabel(item: PlaygroundHistoryItem): string {
    const key =
      item.source_kind === 'video_first_frame'
        ? 'PLAYGROUND.SOURCE_VIDEO'
        : item.source_kind === 'webcam'
          ? 'PLAYGROUND.SOURCE_WEBCAM'
          : item.source_kind === 'camera'
            ? 'PLAYGROUND.SOURCE_CAMERA'
            : 'PLAYGROUND.SOURCE_IMAGE';
    return this.translate.instant(key);
  }

  detectionSubtitle(det: PlaygroundDetection): string | null {
    const matched = det['matched_user'];
    const sim = det['similarity'];
    if (matched && typeof sim === 'number') {
      return this.translate.instant('PLAYGROUND.MATCHED_USER', {
        name: String(matched),
        pct: Math.round(sim * 100),
      });
    }
    if (matched) {
      return String(matched);
    }
    return null;
  }

  openAnnotatedInNewTab(): void {
    const url = this.playgroundResultImageUrl(this.result()?.annotated_image_url);
    if (url) window.open(url, '_blank', 'noopener');
  }

  saveResultToDataset(r: PlaygroundResult): void {
    if (!r.annotated_image_url) return;
    const suggested: BBoxAnnotation[] = (r.detections || [])
      .filter((d) => Array.isArray(d.bbox) && d.bbox.length === 4)
      .map((d, i) => ({
        class_id: i,
        class_name: String(d.label ?? `object_${i}`),
        bbox: (d.bbox as number[]).slice(0, 4) as [number, number, number, number],
        confidence: typeof d.confidence === 'number' ? d.confidence : null,
      }));
    const data: SaveToDatasetDialogData = {
      sourcePath: r.annotated_image_url,
      defaultLabel: this.algorithm(),
      suggestedAnnotations: suggested,
      sourceKind: 'playground',
    };
    this.dialog.open(SaveToDatasetDialogComponent, { ...APP_M3_DIALOG_DEFAULTS, data });
  }

  detectionLabel(det: PlaygroundDetection): string {
    return String(det.label ?? this.translate.instant('PLAYGROUND.DET_UNKNOWN'));
  }

  private startCameraPreview(camera: CameraResponse): void {
    this.cameraPreviewConnecting.set(true);
    this.cameraPreviewError.set(null);
    const companyId = this.queryCompanyId() ?? undefined;
    this.cameraService
      .startPreview(
        { stream_url: camera.stream_url, protocol: camera.protocol, camera_id: camera.id },
        companyId,
      )
      .subscribe({
        next: (res) => {
          this.previewSessionId = res.preview_session_id;
          this.previewWs = this.websocket.connectCameraPreview(res.preview_session_id).subscribe({
            next: (blob) => this.onCameraFrame(blob),
            error: () => {
              this.cameraPreviewConnecting.set(false);
              if (!this.cameraPreviewError()) {
                this.cameraPreviewError.set(this.translate.instant('PLAYGROUND.CAMERA_STREAM_ERROR'));
              }
            },
          });
          this.previewStatusPoll = interval(2000).subscribe(() => this.pollCameraPreviewStatus());
        },
        error: (err) => {
          this.cameraPreviewConnecting.set(false);
          this.cameraPreviewError.set(
            err.error?.detail || this.translate.instant('PLAYGROUND.CAMERA_STREAM_ERROR'),
          );
        },
      });
  }

  private onCameraFrame(blob: Blob): void {
    this.latestCameraBlob = blob;
    this.cameraPreviewConnecting.set(false);
    this.cameraPreviewError.set(null);
    if (this.cameraPreviewUrl) URL.revokeObjectURL(this.cameraPreviewUrl);
    this.cameraPreviewUrl = URL.createObjectURL(blob);
    this.cameraPreviewUrlSignal.set(this.cameraPreviewUrl);
  }

  private pollCameraPreviewStatus(): void {
    if (!this.previewSessionId) return;
    this.cameraService.getPreviewStatus(this.previewSessionId, this.queryCompanyId() ?? undefined).subscribe({
      next: (status) => {
        if (status.status === 'error' || status.preview_error) {
          this.cameraPreviewConnecting.set(false);
          this.cameraPreviewError.set(
            status.preview_error || this.translate.instant('PLAYGROUND.CAMERA_STREAM_ERROR'),
          );
        }
      },
      error: () => undefined,
    });
  }

  private queueCameraInference(): void {
    if (!this.cameraDetecting() || this.cameraInferBusy || !this.latestCameraBlob) return;
    this.cameraInferBusy = true;
    this.loading.set(true);
    const file = new File([this.latestCameraBlob], 'camera-frame.jpg', {
      type: this.latestCameraBlob.type || 'image/jpeg',
    });
    const path = this.modelPath().trim();
    this.studioService
      .playgroundImage(file, this.algorithm(), this.confidence(), path || null, 'camera')
      .subscribe({
        next: (res) => {
          this.result.set(res);
          this.loading.set(false);
          this.cameraInferBusy = false;
          this.resultView.set('annotated');
          this.refreshAuxiliary();
        },
        error: (err) => {
          this.loading.set(false);
          this.cameraInferBusy = false;
          this.stopCameraDetection();
          this.toastErr(err);
        },
      });
  }

  private stopCameraSession(): void {
    this.stopCameraDetection();
    this.previewWs?.unsubscribe();
    this.previewWs = undefined;
    this.previewStatusPoll?.unsubscribe();
    this.previewStatusPoll = undefined;
    const sessionId = this.previewSessionId;
    this.previewSessionId = null;
    this.latestCameraBlob = null;
    this.cameraInferBusy = false;
    this.cameraPreviewConnecting.set(false);
    if (this.cameraPreviewUrl) {
      URL.revokeObjectURL(this.cameraPreviewUrl);
      this.cameraPreviewUrl = null;
    }
    this.cameraPreviewUrlSignal.set(null);
    if (sessionId) {
      this.cameraService.stopPreview(sessionId, this.queryCompanyId() ?? undefined).subscribe({
        error: () => undefined,
      });
    }
  }

  private toastErr(err: { error?: { detail?: string } }): void {
    this.toastr.error(
      err.error?.detail || this.translate.instant('TOAST.ERROR'),
      this.translate.instant('TOAST.ERROR'),
    );
  }

  private dataURItoBlob(dataURI: string): Blob {
    const byteString = atob(dataURI.split(',')[1]);
    const mimeString = dataURI.split(',')[0].split(':')[1].split(';')[0];
    const ab = new ArrayBuffer(byteString.length);
    const ia = new Uint8Array(ab);
    for (let i = 0; i < byteString.length; i++) {
      ia[i] = byteString.charCodeAt(i);
    }
    return new Blob([ab], { type: mimeString });
  }
}
