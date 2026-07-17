import { Component } from '@angular/core';
import { MatIconModule } from '@angular/material/icon';
import { TranslateModule } from '@ngx-translate/core';
import {
  LANDING_SOLUTIONS,
  landingAccentColor,
  type LandingSolution,
} from './landing.models';

@Component({
  selector: 'app-landing-solutions',
  standalone: true,
  imports: [MatIconModule, TranslateModule],
  templateUrl: './landing-solutions.component.html',
  styleUrl: './landing-solutions.component.scss',
})
export class LandingSolutionsComponent {
  readonly solutions = LANDING_SOLUTIONS;

  iconColor(sol: LandingSolution): string {
    return landingAccentColor(sol.color);
  }
}
