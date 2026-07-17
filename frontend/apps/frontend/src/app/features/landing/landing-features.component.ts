import { Component, OnDestroy, OnInit, computed, signal } from '@angular/core';
import { MatIconModule } from '@angular/material/icon';
import { TranslateModule } from '@ngx-translate/core';
import {
  LANDING_FEATURES,
  landingAccentColor,
  type LandingFeature,
} from './landing.models';

@Component({
  selector: 'app-landing-features',
  standalone: true,
  imports: [MatIconModule, TranslateModule],
  templateUrl: './landing-features.component.html',
  styleUrl: './landing-features.component.scss',
})
export class LandingFeaturesComponent implements OnInit, OnDestroy {
  readonly features = LANDING_FEATURES;
  activeIndex = signal(0);
  /** Per-feature: show mock when image failed or not provided. */
  showMock = signal<Record<string, boolean>>({});

  private rotateTimer: ReturnType<typeof setInterval> | null = null;

  ngOnInit(): void {
    // Optimistically attempt the real screenshot for features that declare one;
    // `onImageError` flips to the mock placeholder if the asset is missing.
    // (Previously every feature was forced to `true`, so the <img> was never
    // rendered and a present screenshot could never load.)
    const mock: Record<string, boolean> = {};
    for (const f of this.features) {
      mock[f.id] = !f.imageUrl;
    }
    this.showMock.set(mock);

    this.rotateTimer = setInterval(() => {
      this.activeIndex.update((i) => (i + 1) % this.features.length);
    }, 5000);
  }

  ngOnDestroy(): void {
    if (this.rotateTimer) clearInterval(this.rotateTimer);
  }

  progressKey = signal(0);

  setActive(index: number): void {
    this.activeIndex.set(index);
    this.progressKey.update((k) => k + 1);
  }

  activeFeature(): LandingFeature {
    return this.features[this.activeIndex()];
  }

  iconColor(feat: LandingFeature): string {
    return landingAccentColor(feat.color);
  }

  onImageError(id: string): void {
    this.showMock.update((m) => ({ ...m, [id]: true }));
  }

  onImageLoad(id: string): void {
    this.showMock.update((m) => ({ ...m, [id]: false }));
  }

  useMock(id: string): boolean {
    return this.showMock()[id] !== false;
  }
}
