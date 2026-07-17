import { Component } from '@angular/core';
import { MatIconModule } from '@angular/material/icon';
import { TranslateModule } from '@ngx-translate/core';

interface LandingIndustry {
  icon: string;
  labelKey: string;
}

@Component({
  selector: 'app-landing-trusted',
  standalone: true,
  imports: [MatIconModule, TranslateModule],
  templateUrl: './landing-trusted.component.html',
  styleUrl: './landing-trusted.component.scss',
})
export class LandingTrustedComponent {
  /** Real industry verticals the platform serves (mirrors the Solutions section). */
  readonly industries: LandingIndustry[] = [
    { icon: 'factory', labelKey: 'LANDING.IND_MANUFACTURING' },
    { icon: 'local_hospital', labelKey: 'LANDING.IND_HEALTHCARE' },
    { icon: 'local_shipping', labelKey: 'LANDING.IND_LOGISTICS' },
    { icon: 'storefront', labelKey: 'LANDING.IND_RETAIL' },
    { icon: 'construction', labelKey: 'LANDING.IND_CONSTRUCTION' },
    { icon: 'location_city', labelKey: 'LANDING.IND_SMART_CITY' },
  ];
}
