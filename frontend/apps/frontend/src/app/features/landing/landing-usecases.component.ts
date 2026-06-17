import { Component, signal } from '@angular/core';
import { MatIconModule } from '@angular/material/icon';
import { TranslateModule } from '@ngx-translate/core';
import {
  LANDING_USECASES,
  LANDING_ML_STEPS,
  landingAccentColor,
  type LandingUseCase,
  type LandingMlStep,
} from './landing.models';

@Component({
  selector: 'app-landing-usecases',
  standalone: true,
  imports: [MatIconModule, TranslateModule],
  templateUrl: './landing-usecases.component.html',
  styleUrl: './landing-usecases.component.scss',
})
export class LandingUsecasesComponent {
  readonly useCases = LANDING_USECASES;
  readonly mlSteps = LANDING_ML_STEPS;

  /** Per-step screenshot: hide on load error, fall back to the step icon. */
  failed = signal<Record<number, boolean>>({});

  /** Active step in the workflow showcase (drives the large preview). */
  activeStep = signal(0);

  accent(item: LandingUseCase | LandingMlStep): string {
    return landingAccentColor(item.color);
  }

  setStep(index: number): void {
    this.activeStep.set(index);
  }

  activeMlStep(): LandingMlStep {
    return this.mlSteps[this.activeStep()];
  }

  onImageError(step: number): void {
    this.failed.update((m) => ({ ...m, [step]: true }));
  }

  isFailed(step: number): boolean {
    return this.failed()[step] === true;
  }
}
