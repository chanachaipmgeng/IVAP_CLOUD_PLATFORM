import { Component, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { RouterLink } from '@angular/router';
import { MatIconModule } from '@angular/material/icon';
import { TranslateModule } from '@ngx-translate/core';
import { LANDING_PRICING_TIERS } from './landing.models';

@Component({
  selector: 'app-landing-pricing',
  standalone: true,
  imports: [CommonModule, RouterLink, MatIconModule, TranslateModule],
  templateUrl: './landing-pricing.component.html',
  styleUrl: './landing-pricing.component.scss',
})
export class LandingPricingComponent {
  readonly tiers = LANDING_PRICING_TIERS;
  hoveredTier = signal<string | null>(null);
}
