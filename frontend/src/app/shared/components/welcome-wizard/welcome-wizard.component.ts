import { Component, inject, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatDialogRef, MatDialogModule } from '@angular/material/dialog';
import { TranslateModule } from '@ngx-translate/core';

@Component({
  selector: 'app-welcome-wizard',
  standalone: true,
  imports: [CommonModule, MatButtonModule, MatIconModule, MatDialogModule, TranslateModule],
  template: `
    <div class="relative overflow-hidden bg-primary" style="background: var(--bg-card); min-height: 480px;">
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
            <div class="w-24 h-24 rounded-full flex items-center justify-center mb-6 bg-cyan-500/10 text-cyan-500">
              <mat-icon class="!text-5xl !w-12 !h-12 animate-bounce">rocket_launch</mat-icon>
            </div>
            <h2 class="text-3xl font-bold text-primary mb-3">Welcome to IVAP</h2>
            <p class="text-muted max-w-sm">The intelligent AI Vision platform. Let's get your workspace set up for success in just a few steps.</p>
          </ng-container>

          <!-- Slide 2 -->
          <ng-container *ngIf="currentStep() === 1">
            <div class="w-24 h-24 rounded-full flex items-center justify-center mb-6 bg-emerald-500/10 text-emerald-500">
              <mat-icon class="!text-5xl !w-12 !h-12">videocam</mat-icon>
            </div>
            <h2 class="text-3xl font-bold text-primary mb-3">Connect Cameras</h2>
            <p class="text-muted max-w-sm">Start by connecting your RTSP streams. Our system will automatically process and analyze the feed in real-time.</p>
          </ng-container>

          <!-- Slide 3 -->
          <ng-container *ngIf="currentStep() === 2">
            <div class="w-24 h-24 rounded-full flex items-center justify-center mb-6 bg-purple-500/10 text-purple-500">
              <mat-icon class="!text-5xl !w-12 !h-12">account_tree</mat-icon>
            </div>
            <h2 class="text-3xl font-bold text-primary mb-3">Create Pipelines</h2>
            <p class="text-muted max-w-sm">Build AI pipelines using Face Recognition, LPR, or custom algorithms to generate actionable alerts.</p>
          </ng-container>
        </div>

        <!-- Footer / Controls -->
        <div class="mt-8 flex items-center justify-between">
          <div class="flex gap-2">
            <button class="w-2 h-2 rounded-full transition-colors" [class.bg-cyan-500]="currentStep() === 0" [class.bg-gray-600]="currentStep() !== 0" (click)="setStep(0)"></button>
            <button class="w-2 h-2 rounded-full transition-colors" [class.bg-emerald-500]="currentStep() === 1" [class.bg-gray-600]="currentStep() !== 1" (click)="setStep(1)"></button>
            <button class="w-2 h-2 rounded-full transition-colors" [class.bg-purple-500]="currentStep() === 2" [class.bg-gray-600]="currentStep() !== 2" (click)="setStep(2)"></button>
          </div>
          
          <div class="flex gap-3">
            <button *ngIf="currentStep() > 0" mat-button (click)="prev()" class="text-muted">Back</button>
            <button *ngIf="currentStep() < 2" mat-flat-button class="btn-cyber-primary px-6" (click)="next()">Next</button>
            <button *ngIf="currentStep() === 2" mat-flat-button class="btn-cyber-primary px-6" (click)="close()">Get Started</button>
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
