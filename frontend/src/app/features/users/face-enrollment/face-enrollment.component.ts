import { Component, inject, signal } from '@angular/core';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { MatCardModule } from '@angular/material/card';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatTabsModule } from '@angular/material/tabs';
import { ToastrService } from 'ngx-toastr';
import { WebcamImage, WebcamModule } from 'ngx-webcam';
import { Subject, Observable } from 'rxjs';
import { UserService } from '../../../core/services/user.service';
import { FileDropZoneDirective } from '../../../shared/directives/file-drop-zone.directive';

@Component({
  selector: 'app-face-enrollment',
  standalone: true,
  imports: [MatCardModule, MatButtonModule, MatIconModule, MatTabsModule, WebcamModule, RouterLink, FileDropZoneDirective],
  templateUrl: './face-enrollment.component.html',
})
export class FaceEnrollmentComponent {
  private route = inject(ActivatedRoute);
  private userService = inject(UserService);
  private toastr = inject(ToastrService);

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
            resp.body?.message ??
              'Queued for AI worker; refresh the user list in a few seconds to see face status.',
            'Face Enrollment',
          );
        } else {
          this.toastr.success('Face image uploaded successfully', 'Face Enrollment');
        }
        this.selectedFile.set(null);
        this.webcamImage.set(null);
      },
      error: (err) => {
        this.toastr.error(err.error?.detail || 'Upload failed', 'Error');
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
