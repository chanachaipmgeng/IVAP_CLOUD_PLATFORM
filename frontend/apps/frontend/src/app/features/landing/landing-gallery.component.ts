import { Component, signal } from '@angular/core';
import { MatIconModule } from '@angular/material/icon';
import { TranslateModule } from '@ngx-translate/core';
import {
  LANDING_GALLERY,
  landingAccentColor,
  type LandingGalleryShot,
} from './landing.models';

import { CarouselComponent } from '@app/shared/components/carousel/carousel.component';

@Component({
  selector: 'app-landing-gallery',
  standalone: true,
  imports: [MatIconModule, TranslateModule, CarouselComponent],
  templateUrl: './landing-gallery.component.html',
  styleUrl: './landing-gallery.component.scss',
})
export class LandingGalleryComponent {
  readonly shots = LANDING_GALLERY;

  /** Per-shot: hide the image and show the icon caption if it fails to load. */
  failed = signal<Record<string, boolean>>({});

  iconColor(shot: LandingGalleryShot): string {
    return landingAccentColor(shot.color);
  }

  onImageError(id: string): void {
    this.failed.update((m) => ({ ...m, [id]: true }));
  }

  isFailed(id: string): boolean {
    return this.failed()[id] === true;
  }
}
