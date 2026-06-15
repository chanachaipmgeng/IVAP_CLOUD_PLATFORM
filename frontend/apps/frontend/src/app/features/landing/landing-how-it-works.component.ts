import { Component } from '@angular/core';
import { MatIconModule } from '@angular/material/icon';
import { TranslateModule } from '@ngx-translate/core';
import { LANDING_STEPS } from './landing.models';

@Component({
  selector: 'app-landing-how-it-works',
  standalone: true,
  imports: [MatIconModule, TranslateModule],
  templateUrl: './landing-how-it-works.component.html',
  styleUrl: './landing-how-it-works.component.scss',
})
export class LandingHowItWorksComponent {
  readonly steps = LANDING_STEPS;
  readonly stepIcons = ['videocam', 'account_tree', 'memory', 'notifications_active', 'dashboard'];
}
