import { Component } from '@angular/core';
import { MatIconModule } from '@angular/material/icon';
import { TranslateModule } from '@ngx-translate/core';
import { LANDING_TESTIMONIALS } from './landing.models';

@Component({
  selector: 'app-landing-testimonials',
  standalone: true,
  imports: [MatIconModule, TranslateModule],
  templateUrl: './landing-testimonials.component.html',
  styleUrl: './landing-testimonials.component.scss',
})
export class LandingTestimonialsComponent {
  readonly testimonials = LANDING_TESTIMONIALS;
}
