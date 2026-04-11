import { Component, inject, signal } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatSelectModule } from '@angular/material/select';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { ToastrService } from 'ngx-toastr';
import { AIStudioService } from '../../../core/services/ai-studio.service';
import { PlaygroundResult } from '../../../core/models';

@Component({
  selector: 'app-playground',
  standalone: true,
  imports: [MatButtonModule, MatIconModule, MatSelectModule, MatFormFieldModule, MatProgressBarModule],
  templateUrl: './playground.component.html',
})
export class PlaygroundComponent {
  private studioService = inject(AIStudioService);
  private toastr = inject(ToastrService);

  selectedFile = signal<File | null>(null);
  previewUrl = signal<string | null>(null);
  algorithm = signal('yolov8');
  confidence = signal(0.5);
  loading = signal(false);
  result = signal<PlaygroundResult | null>(null);

  onFileSelected(event: Event): void {
    const input = event.target as HTMLInputElement;
    if (input.files && input.files[0]) {
      const file = input.files[0];
      this.selectedFile.set(file);
      this.previewUrl.set(URL.createObjectURL(file));
      this.result.set(null);
    }
  }

  runInference(): void {
    const file = this.selectedFile();
    if (!file) return;
    this.loading.set(true);
    this.studioService.playgroundImage(file, this.algorithm(), this.confidence()).subscribe({
      next: (res) => { this.result.set(res); this.loading.set(false); },
      error: (err) => { this.loading.set(false); this.toastr.error(err.error?.detail || 'Inference failed', 'Error'); },
    });
  }
}
