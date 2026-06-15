import { Component, inject, signal } from '@angular/core';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { MatCardModule } from '@angular/material/card';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatTabsModule } from '@angular/material/tabs';
import { ToastrService } from 'ngx-toastr';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { WebcamImage, WebcamModule } from 'ngx-webcam';
import { Subject, Observable } from 'rxjs';
import { UserService } from '../../../core/services/user.service';
import { FileDropZoneDirective } from '../../../shared/directives/file-drop-zone.directive';

@Component({
  selector: 'app-face-enrollment',
  standalone: true,
  host: { class: 'ivap-m3-native block' },
  imports: [MatCardModule, MatButtonModule, MatIconModule, MatTabsModule, WebcamModule, RouterLink, FileDropZoneDirective, TranslateModule],
  templateUrl: './face-enrollment.component.html',
})
export class FaceEnrollmentComponent {
  private route = inject(ActivatedRoute);
  private userService = inject(UserService);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);

  userId = this.route.snapshot.paramMap.get('id')!;
  selectedFile = signal<File | null>(null);
  uploading = signal(false);
  webcamImage = signal<WebcamImage | null>(null);

  private trigger = new Subject<void>();
  triggerObservable: Observable<void> = this.trigger.asObservable();

  onFileSelected(event: Event): void {
    const input = event.target as HTMLInputElement;
    if (input.files?.[0]) {
      this.applySelectedFile(input.files[0]);
      input.value = '';
    }
  }

  onFilesDropped(files: File[]): void {
    const file = files[0];
    if (file) this.applySelectedFile(file);
  }

  private applySelectedFile(file: File): void {
    this.selectedFile.set(file);
    this.webcamImage.set(null);
  }

  captureImage(): void {
    this.trigger.next();
  }

  onImageCaptured(image: WebcamImage): void {
    this.webcamImage.set(image);
    this.selectedFile.set(null);

    const blob = this.dataURItoBlob(image.imageAsDataUrl);
    this.selectedFile.set(new File([blob], 'face-capture.jpg', { type: 'image/jpeg' }));
  }

  upload(): void {
    const file = this.selectedFile();
    if (!file) return;
    this.uploading.set(true);
    this.userService.uploadFace(this.userId, file).subscribe({
      next: (resp) => {
        this.uploading.set(false);
        if (resp.status === 202) {
          this.toastr.info(
            resp.body?.message ?? this.translate.instant('FACE_ENROLL.UPLOAD_QUEUED'),
            this.translate.instant('FACE_ENROLL.TITLE'),
          );
        } else {
          this.toastr.success(this.translate.instant('FACE_ENROLL.UPLOAD_SUCCESS'), this.translate.instant('FACE_ENROLL.TITLE'));
        }
        this.selectedFile.set(null);
        this.webcamImage.set(null);
      },
      error: (err) => {
        this.toastr.error(err.error?.detail || this.translate.instant('FACE_ENROLL.UPLOAD_FAIL'), this.translate.instant('COMMON.ERROR'));
        this.uploading.set(false);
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
