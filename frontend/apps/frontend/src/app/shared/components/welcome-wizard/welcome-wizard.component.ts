import { Component, inject, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatDialogRef, MatDialogModule } from '@angular/material/dialog';
import { TranslateModule } from '@ngx-translate/core';

@Component({
  selector: 'app-welcome-wizard',
  standalone: true,
  host: {
    class: 'ivap-m3-native block',
  },
  imports: [CommonModule, MatButtonModule, MatIconModule, MatDialogModule, TranslateModule],
  template: `
    <div class="relative overflow-hidden ivap-panel" style="min-height: 480px;">
      <!-- Abstract Background -->
      <div class="absolute top-0 right-0 w-64 h-64 bg-cyan-500/10 rounded-full blur-3xl -translate-y-1/2 translate-x-1/2"></div>
      <div class="absolute bottom-0 left-0 w-64 h-64 bg-emerald-500/10 rounded-full blur-3xl translate-y-1/2 -translate-x-1/2"></div>
      
      <button mat-icon-button (click)="close()" class="absolute top-2 right-2 z-10 text-muted">
        <mat-icon>close</mat-icon>
      </button>

      <div class="flex flex-col h-full p-8 relative z-10">
        <!-- Slides -->
        <div class="flex-1 flex flex-col items-center justify-center text-center transition-opacity duration-300">
          <!-- Slide 1 -->
          <ng-container *ngIf="currentStep() === 0">
            <div class="icon-tile icon-tile--4xl w-24 h-24 rounded-full mb-6 bg-cyan-500/10 text-cyan-500">
              <mat-icon class="animate-bounce">rocket_launch</mat-icon>
            </div>
            <h2 class="text-3xl font-bold text-primary mb-3">Welcome to IVAP</h2>
            <p class="text-muted max-w-sm">The intelligent AI Vision platform. Let's get your workspace set up for success in just a few steps.</p>
          </ng-container>

          <!-- Slide 2 -->
          <ng-container *ngIf="currentStep() === 1">
            <div class="icon-tile icon-tile--4xl w-24 h-24 rounded-full mb-6 bg-emerald-500/10 text-emerald-500">
              <mat-icon>videocam</mat-icon>
            </div>
            <h2 class="text-3xl font-bold text-primary mb-3">Connect Cameras</h2>
            <p class="text-muted max-w-sm">Start by connecting your RTSP streams. Our system will automatically process and analyze the feed in real-time.</p>
          </ng-container>

          <!-- Slide 3 -->
          <ng-container *ngIf="currentStep() === 2">
            <div class="icon-tile icon-tile--4xl w-24 h-24 rounded-full mb-6 bg-purple-500/10 text-purple-500">
              <mat-icon>account_tree</mat-icon>
            </div>
            <h2 class="text-3xl font-bold text-primary mb-3">Create Pipelines</h2>
            <p class="text-muted max-w-sm">Build AI pipelines using Face Recognition, LPR, or custom algorithms to generate actionable alerts.</p>
          </ng-container>
        </div>

        <!-- Footer / Controls -->
        <div class="mt-8 flex items-center justify-between">
          <div class="flex gap-2" role="tablist" aria-label="Wizard steps">
            @for (step of [0, 1, 2]; track step) {
              <button
                type="button"
                class="wizard-step-dot !min-w-8 !min-h-8 !w-8 !h-8 inline-flex items-center justify-center rounded-full p-0 border-0 bg-transparent cursor-pointer"
                [attr.aria-label]="'Step ' + (step + 1)"
                [attr.aria-current]="currentStep() === step ? 'step' : null"
                (click)="setStep(step)"
              >
                <span
                  class="block rounded-full transition-colors"
                  [class.w-2]="currentStep() !== step"
                  [class.h-2]="currentStep() !== step"
                  [class.w-2.5]="currentStep() === step"
                  [class.h-2.5]="currentStep() === step"
                  [class.bg-cyan-500]="step === 0 && currentStep() === step"
                  [class.bg-emerald-500]="step === 1 && currentStep() === step"
                  [class.bg-purple-500]="step === 2 && currentStep() === step"
                  [class.bg-gray-600]="currentStep() !== step"
                ></span>
              </button>
            }
          </div>
          
          <div class="flex gap-3">
            <button *ngIf="currentStep() > 0" mat-stroked-button (click)="prev()" class="text-muted">Back</button>
            <button *ngIf="currentStep() < 2" mat-flat-button color="primary" class="px-6" type="button" (click)="next()">Next</button>
            <button *ngIf="currentStep() === 2" mat-flat-button color="primary" class="px-6" type="button" (click)="close()">Get Started</button>
          </div>
        </div>
      </div>
    </div>
  `
})
export class WelcomeWizardComponent {
  private dialogRef = inject(MatDialogRef<WelcomeWizardComponent>);
  currentStep = signal(0);

  next() {
    if (this.currentStep() < 2) {
      this.currentStep.update(v => v + 1);
    }
  }

  prev() {
    if (this.currentStep() > 0) {
      this.currentStep.update(v => v - 1);
    }
  }

  setStep(index: number) {
    this.currentStep.set(index);
  }

  close() {
    this.dialogRef.close(true);
  }
}
