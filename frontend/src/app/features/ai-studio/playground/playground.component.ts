import { Component, inject, OnInit, signal } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatSelectModule } from '@angular/material/select';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { MatTabsModule, MatTabChangeEvent } from '@angular/material/tabs';
import { ToastrService } from 'ngx-toastr';
import { forkJoin, Observable, Subject } from 'rxjs';
import { WebcamImage, WebcamModule } from 'ngx-webcam';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { AIStudioService } from '../../../core/services/ai-studio.service';
import { AIModelService } from '../../../core/services/ai-model.service';
import { AuthService } from '../../../core/services/auth.service';
import { AIModelResponse, PlaygroundResult } from '../../../core/models';
import { resolveApiMediaUrl } from '../../../core/utils/api-media-url';
import { MediaStreamKind } from '../../../core/models/media-stream-kind';
import { MediaPlayerComponent } from '../../../shared/components/media-player/media-player.component';

type PlaygroundInputTab = 'image' | 'video' | 'webcam';

@Component({
  selector: 'app-playground',
  standalone: true,
  imports: [
    MatButtonModule,
    MatIconModule,
    MatSelectModule,
    MatFormFieldModule,
    MatProgressBarModule,
    MatTabsModule,
    WebcamModule,
    MediaPlayerComponent,
    TranslateModule,
  ],
  templateUrl: './playground.component.html',
})
export class PlaygroundComponent implements OnInit {
  readonly playgroundStreamKinds = [MediaStreamKind.Html5Playground];
  readonly webcamStreamKinds = [MediaStreamKind.WebcamNgxCapture];
  readonly playgroundResultKinds = [MediaStreamKind.PlaygroundResult];

  private studioService = inject(AIStudioService);
  private aiModelService = inject(AIModelService);
  private authService = inject(AuthService);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);

  inputTab = signal<PlaygroundInputTab>('image');
  selectedFile = signal<File | null>(null);
  previewUrl = signal<string | null>(null);
  algorithm = signal('yolov8');
  confidence = signal(0.5);
  /** YOLO / InsightFace weight path under worker (e.g. ``/app/models_store/foo.pt``). */
  modelPath = signal<string>('');
  aiModels = signal<AIModelResponse[]>([]);
  loading = signal(false);
  result = signal<PlaygroundResult | null>(null);

  /** Resolve `/playground/...` for ng serve + Docker (same pattern as snapshots/clips). */
  playgroundResultImageUrl(url: string | null | undefined): string | null {
    return resolveApiMediaUrl(url);
  }

  webcamImage = signal<WebcamImage | null>(null);
  private webcamTrigger = new Subject<void>();
  webcamTrigger$: Observable<void> = this.webcamTrigger.asObservable();

  ngOnInit(): void {
    forkJoin({ me: this.authService.getMe() }).subscribe({
      next: ({ me }) => {
        this.aiModelService.listForCompany(me.company_id ?? undefined).subscribe({
          next: (m) => this.aiModels.set(m),
          error: (err) => this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR'), this.translate.instant('TOAST.ERROR')),
        });
      },
      error: (err) => this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR'), this.translate.instant('TOAST.ERROR')),
    });
  }

  onTabChange(ev: MatTabChangeEvent): void {
    const tabs: PlaygroundInputTab[] = ['image', 'video', 'webcam'];
    this.inputTab.set(tabs[ev.index] ?? 'image');
    this.clearInput();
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
  }

  onImageFileSelected(event: Event): void {
    const input = event.target as HTMLInputElement;
    if (input.files && input.files[0]) {
      const file = input.files[0];
      this.selectedFile.set(file);
      this.previewUrl.set(URL.createObjectURL(file));
      this.result.set(null);
    }
  }

  onVideoFileSelected(event: Event): void {
    const input = event.target as HTMLInputElement;
    if (input.files && input.files[0]) {
      const file = input.files[0];
      this.selectedFile.set(file);
      this.previewUrl.set(URL.createObjectURL(file));
      this.result.set(null);
    }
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
  }

  runInference(): void {
    const file = this.selectedFile();
    if (!file) return;
    this.loading.set(true);
    const path = this.modelPath().trim();
    const useVideo =
      this.inputTab() === 'video' || (file.type.startsWith('video/') && this.inputTab() !== 'webcam');
    const req = useVideo
      ? this.studioService.playgroundVideo(file, this.algorithm(), this.confidence(), path || null)
      : this.studioService.playgroundImage(file, this.algorithm(), this.confidence(), path || null);
    req.subscribe({
      next: (res) => {
        this.result.set(res);
        this.loading.set(false);
      },
      error: (err) => {
        this.loading.set(false);
        this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR'), this.translate.instant('TOAST.ERROR'));
      },
    });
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
