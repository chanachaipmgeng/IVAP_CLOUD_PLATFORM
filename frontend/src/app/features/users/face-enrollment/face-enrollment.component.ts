import { Component, inject } from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { MatCardModule } from '@angular/material/card';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatSnackBar, MatSnackBarModule } from '@angular/material/snack-bar';
import { UserService } from '../../../core/services/user.service';

@Component({
  selector: 'app-face-enrollment',
  standalone: true,
  imports: [MatCardModule, MatButtonModule, MatIconModule, MatSnackBarModule],
  templateUrl: './face-enrollment.component.html',
})
export class FaceEnrollmentComponent {
  private route = inject(ActivatedRoute);
  private userService = inject(UserService);
  private snackBar = inject(MatSnackBar);

  userId = this.route.snapshot.paramMap.get('id')!;
  selectedFile: File | null = null;
  uploading = false;

  onFileSelected(event: Event): void {
    const input = event.target as HTMLInputElement;
    if (input.files?.length) {
      this.selectedFile = input.files[0];
    }
  }

  upload(): void {
    if (!this.selectedFile) return;
    this.uploading = true;
    this.userService.uploadFace(this.userId, this.selectedFile).subscribe({
      next: () => {
        this.snackBar.open('Face image uploaded successfully', 'Close', { duration: 3000 });
        this.uploading = false;
        this.selectedFile = null;
      },
      error: (err) => {
        this.snackBar.open(err.error?.detail || 'Upload failed', 'Close', { duration: 4000 });
        this.uploading = false;
      },
    });
  }
}
