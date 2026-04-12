import { Component, inject, OnInit, signal } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatSelectModule } from '@angular/material/select';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { ToastrService } from 'ngx-toastr';
import { forkJoin } from 'rxjs';
import { AIStudioService } from '../../../core/services/ai-studio.service';
import { AIModelService } from '../../../core/services/ai-model.service';
import { AuthService } from '../../../core/services/auth.service';
import { AIModelResponse, PlaygroundResult } from '../../../core/models';

@Component({
  selector: 'app-playground',
  standalone: true,
  imports: [MatButtonModule, MatIconModule, MatSelectModule, MatFormFieldModule, MatProgressBarModule],
  templateUrl: './playground.component.html',
})
export class PlaygroundComponent implements OnInit {
  private studioService = inject(AIStudioService);
  private aiModelService = inject(AIModelService);
  private authService = inject(AuthService);
  private toastr = inject(ToastrService);

  selectedFile = signal<File | null>(null);
  previewUrl = signal<string | null>(null);
  algorithm = signal('yolov8');
  confidence = signal(0.5);
  /** YOLO / InsightFace weight path under worker (e.g. ``/app/models_store/foo.pt``). */
  modelPath = signal<string>('');
  aiModels = signal<AIModelResponse[]>([]);
  loading = signal(false);
  result = signal<PlaygroundResult | null>(null);

  ngOnInit(): void {
    forkJoin({ me: this.authService.getMe() }).subscribe({
      next: ({ me }) => {
        this.aiModelService.listForCompany(me.company_id ?? undefined).subscribe({
          next: (m) => this.aiModels.set(m),
          error: (err) => this.toastr.error(err.error?.detail || 'Failed to load models', 'Error'),
        });
      },
      error: (err) => this.toastr.error(err.error?.detail || 'Failed to load user', 'Error'),
    });
  }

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
    const path = this.modelPath().trim();
    this.studioService
      .playgroundImage(file, this.algorithm(), this.confidence(), path || null)
      .subscribe({
        next: (res) => {
          this.result.set(res);
          this.loading.set(false);
        },
        error: (err) => {
          this.loading.set(false);
          this.toastr.error(err.error?.detail || 'Inference failed', 'Error');
        },
      });
  }
}
