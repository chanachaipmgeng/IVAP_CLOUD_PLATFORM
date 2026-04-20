import { Component, ElementRef, ViewChild, inject, signal } from '@angular/core';
import { Router } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { MatDialogModule, MAT_DIALOG_DATA, MatDialogRef } from '@angular/material/dialog';
import { MatIconModule } from '@angular/material/icon';
import { MatTabsModule } from '@angular/material/tabs';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { ToastrService } from 'ngx-toastr';
import { TranslateModule } from '@ngx-translate/core';
import { UserService } from '../../core/services/user.service';
import { TokenService } from '../../core/services/token.service';
import { UserResponse } from '../../core/models';
import { MediaStreamKind } from '../../core/models/media-stream-kind';
import { MediaPlayerComponent } from '../../shared/components/media-player/media-player.component';

@Component({
  selector: 'app-face-enroll-dialog',
  standalone: true,
  imports: [
    MatDialogModule,
    MatButtonModule,
    MatIconModule,
    MatTabsModule,
    MatProgressBarModule,
    MediaPlayerComponent,
    TranslateModule,
  ],
  template: `
    <h2 mat-dialog-title class="flex items-center gap-2">
      <mat-icon style="color: var(--accent-purple);">face</mat-icon>
      ลงทะเบียนใบหน้า — {{ data.full_name }}
    </h2>

    <mat-dialog-content class="!min-w-[500px]">
      <p
        class="text-[11px] leading-relaxed rounded-lg px-3 py-2 mb-3 cyber-border"
        style="color: var(--text-muted); background: rgba(139, 92, 246, 0.06);"
      >
        {{ 'USERS.FACE_ENROLL_SCOPE_HINT' | translate }}
      </p>
      <mat-tab-group (selectedIndexChange)="onTabChange($event)">
        <!-- Tab 1: Upload -->
        <mat-tab label="อัปโหลดรูปภาพ">
          <div class="py-4">
            <div
              class="border-2 border-dashed border-gray-600 rounded-xl p-8 text-center transition-colors cursor-pointer hover:border-cyan-500"
              (click)="fileInput.click()">
              <input #fileInput type="file" accept="image/jpeg,image/png,image/webp" class="hidden" (change)="onFileSelected($event)" />

              @if (!previewUrl()) {
                <mat-icon class="!text-5xl text-gray-500 mb-2">cloud_upload</mat-icon>
                <p class="text-gray-400">คลิกเพื่อเลือกรูปภาพใบหน้า</p>
                <p class="text-xs text-gray-500 mt-1">รองรับ JPEG, PNG, WebP (ไม่เกิน 10MB)</p>
              } @else {
                <img [src]="previewUrl()" alt="preview" class="max-h-64 mx-auto rounded-lg" />
              }
            </div>
          </div>
        </mat-tab>

        <!-- Tab 2: Webcam -->
        <mat-tab label="ถ่ายรูปผ่านกล้อง">
          <div class="py-4 flex flex-col items-center gap-4">
            <div class="relative w-80 h-60 bg-gray-900 rounded-xl overflow-hidden">
              <app-media-player
                #enrollVideo
                variant="html5"
                [kinds]="enrollStreamKinds"
                [shellClass]="'relative w-full h-full'"
                [hostBg]="'transparent'"
                [html5Controls]="false"
                [html5Autoplay]="true"
                [html5HostClass]="'w-full h-full'"
                [html5VideoClass]="'w-full h-full object-cover'"
              />
              <canvas #canvasEl class="hidden"></canvas>
              <!-- Face guide overlay -->
              <div class="absolute inset-0 flex items-center justify-center pointer-events-none">
                <div class="w-40 h-52 border-2 border-cyan-400/50 rounded-[40%] shadow-[0_0_15px_rgba(0,200,255,0.2)]"></div>
              </div>
            </div>

            @if (!capturedUrl()) {
              <button mat-flat-button color="primary" (click)="capturePhoto()" [disabled]="!cameraReady()">
                <mat-icon>photo_camera</mat-icon> ถ่ายรูป
              </button>
            } @else {
              <div class="flex flex-col items-center gap-2">
                <img [src]="capturedUrl()" alt="captured" class="max-h-48 rounded-lg" />
                <div class="flex gap-2">
                  <button mat-stroked-button (click)="retakePhoto()">
                    <mat-icon>refresh</mat-icon> ถ่ายใหม่
                  </button>
                </div>
              </div>
            }
          </div>
        </mat-tab>
      </mat-tab-group>

      @if (saving()) {
        <mat-progress-bar mode="indeterminate" class="mt-2"></mat-progress-bar>
        <p class="text-xs text-gray-400 text-center mt-1">กำลังสกัดเวกเตอร์ใบหน้า...</p>
      }
    </mat-dialog-content>

    <mat-dialog-actions align="end" class="!flex !flex-wrap !justify-between !gap-2 !items-center">
      <button mat-stroked-button type="button" (click)="openFullPage()" class="!rounded-lg">
        <mat-icon class="!align-middle !text-lg">open_in_new</mat-icon>
        เปิดหน้าเต็ม (กล้อง ngx-webcam)
      </button>
      <div class="flex flex-wrap gap-2 justify-end">
        <button mat-button (click)="close()">ยกเลิก</button>
        <button mat-flat-button color="primary" [disabled]="!canSave() || saving()" (click)="save()">
          <mat-icon>check</mat-icon> ลงทะเบียน
        </button>
      </div>
    </mat-dialog-actions>
  `,
})
export class FaceEnrollDialogComponent {
  readonly enrollStreamKinds = [MediaStreamKind.Html5FaceEnrollWebcam];

  data: UserResponse = inject(MAT_DIALOG_DATA);
  private dialogRef = inject(MatDialogRef<FaceEnrollDialogComponent>);
  private userService = inject(UserService);
  private toastr = inject(ToastrService);
  private router = inject(Router);
  private tokenService = inject(TokenService);

  @ViewChild('enrollVideo') enrollVideo?: MediaPlayerComponent;
  @ViewChild('canvasEl') canvasRef!: ElementRef<HTMLCanvasElement>;

  previewUrl = signal<string | null>(null);
  capturedUrl = signal<string | null>(null);
  selectedFile = signal<File | null>(null);
  capturedBlob = signal<Blob | null>(null);
  cameraReady = signal(false);
  saving = signal(false);
  activeTab = signal(0);

  private stream: MediaStream | null = null;

  canSave(): boolean {
    return !!this.selectedFile() || !!this.capturedBlob();
  }

  onTabChange(index: number): void {
    this.activeTab.set(index);
    if (index === 1) {
      this.startCamera();
    } else {
      this.stopCamera();
    }
  }

  onFileSelected(event: Event): void {
    const input = event.target as HTMLInputElement;
    if (input.files?.[0]) {
      const file = input.files[0];
      this.selectedFile.set(file);
      this.revokeUrl(this.previewUrl());
      this.previewUrl.set(URL.createObjectURL(file));
      this.revokeUrl(this.capturedUrl());
      this.capturedBlob.set(null);
      this.capturedUrl.set(null);
    }
  }

  async startCamera(): Promise<void> {
    try {
      this.stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'user', width: 640, height: 480 } });
      const el = this.enrollVideo?.nativeVideo();
      if (el) {
        el.srcObject = this.stream;
      }
      this.cameraReady.set(true);
    } catch {
      this.toastr.error('ไม่สามารถเข้าถึงกล้องได้', 'Error');
    }
  }

  capturePhoto(): void {
    const video = this.enrollVideo?.nativeVideo();
    if (!video) return;
    const canvas = this.canvasRef.nativeElement;
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    canvas.getContext('2d')!.drawImage(video, 0, 0);

    canvas.toBlob((blob) => {
      if (blob) {
        this.capturedBlob.set(blob);
        this.revokeUrl(this.capturedUrl());
        this.capturedUrl.set(URL.createObjectURL(blob));
        this.selectedFile.set(null);
        this.revokeUrl(this.previewUrl());
        this.previewUrl.set(null);
        this.stopCamera();
      }
    }, 'image/jpeg', 0.9);
  }

  retakePhoto(): void {
    this.capturedBlob.set(null);
    this.revokeUrl(this.capturedUrl());
    this.capturedUrl.set(null);
    this.startCamera();
  }

  save(): void {
    this.saving.set(true);

    const file = this.selectedFile();
    const blob = this.capturedBlob();

    const obs$ = file
      ? this.userService.uploadFace(this.data.id, file)
      : this.userService.enrollFaceBlob(this.data.id, blob!);

    obs$.subscribe({
      next: (resp) => {
        this.saving.set(false);
        if (resp.status === 202) {
          this.toastr.info(
            resp.body?.message ??
              'ส่งคิวไปยัง AI Worker แล้ว การลงทะเบียนจะเสร็จในไม่กี่วินาที กรุณารีเฟรชรายการผู้ใช้เพื่อดูสถานะ',
            'กำลังประมวลผล',
          );
        } else {
          this.toastr.success('ลงทะเบียนใบหน้าสำเร็จ', 'สำเร็จ');
        }
        this.dialogRef.close(true);
      },
      error: (err) => {
        this.saving.set(false);
        this.toastr.error(err.error?.detail || 'ลงทะเบียนใบหน้าล้มเหลว', 'Error');
      },
    });
  }

  close(): void {
    this.stopCamera();
    this.revokeUrl(this.previewUrl());
    this.revokeUrl(this.capturedUrl());
    this.dialogRef.close(false);
  }

  /** Full-page enrollment uses ngx-webcam and the same upload API; useful on mobile or when dialog is cramped. */
  openFullPage(): void {
    this.stopCamera();
    this.revokeUrl(this.previewUrl());
    this.revokeUrl(this.capturedUrl());
    this.dialogRef.close(false);
    const q: Record<string, string> = {};
    if (this.tokenService.getRole() === 'superadmin' && this.data.company_id) {
      q['company_id'] = this.data.company_id;
    }
    void this.router.navigate(['/app', 'users', this.data.id, 'face'], { queryParams: q });
  }

  private stopCamera(): void {
    const el = this.enrollVideo?.nativeVideo();
    if (el) el.srcObject = null;
    this.stream?.getTracks().forEach((t) => t.stop());
    this.stream = null;
    this.cameraReady.set(false);
  }

  private revokeUrl(url: string | null): void {
    if (url) URL.revokeObjectURL(url);
  }
}
