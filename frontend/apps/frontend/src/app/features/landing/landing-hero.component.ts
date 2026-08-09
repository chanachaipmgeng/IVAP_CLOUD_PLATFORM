import { Component, OnInit, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { TranslateModule } from '@ngx-translate/core';

interface HeroMetricTarget {
  to: number;
  dec: number;
  suffix: string;
}

@Component({
  selector: 'app-landing-hero',
  standalone: true,
  imports: [RouterLink, MatButtonModule, MatIconModule, TranslateModule],
  templateUrl: './landing-hero.component.html',
  // Split: layout/text vs the animated smart-camera scene (keeps each under the style budget).
  styleUrls: ['./landing-hero.component.scss', './landing-hero-visual.scss'],
})
export class LandingHeroComponent implements OnInit {
  /** Camera-grid footer metrics — animated from 0 on load. */
  private readonly targets: HeroMetricTarget[] = [
    { to: 24, dec: 0, suffix: '' },
    { to: 3, dec: 0, suffix: '' },
    { to: 99.2, dec: 1, suffix: '%' },
    { to: 119, dec: 0, suffix: '+' },
  ];

  readonly metricDisplay = signal<string[]>(
    this.targets.map((t) => this.format(0, t.dec, t.suffix)),
  );

  ngOnInit(): void {
    const reduce =
      typeof matchMedia !== 'undefined' &&
      matchMedia('(prefers-reduced-motion: reduce)').matches;

    if (reduce || typeof requestAnimationFrame === 'undefined') {
      this.metricDisplay.set(this.targets.map((t) => this.format(t.to, t.dec, t.suffix)));
      return;
    }

    const duration = 1400;
    const start = performance.now();
    const tick = (now: number): void => {
      const p = Math.min(1, (now - start) / duration);
      const eased = 1 - Math.pow(1 - p, 3); // easeOutCubic
      this.metricDisplay.set(
        this.targets.map((t) => this.format(t.to * eased, t.dec, t.suffix)),
      );
      if (p < 1) requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  }

  private format(value: number, dec: number, suffix: string): string {
    return value.toFixed(dec) + suffix;
  }

  scrollToFeatures(): void {
    document.getElementById('features')?.scrollIntoView({ behavior: 'smooth' });
  }
}
