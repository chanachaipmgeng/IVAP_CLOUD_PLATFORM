import { Component, inject, input, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { TranslateModule } from '@ngx-translate/core';
import { ThemeService } from '../../core/services/theme.service';
import { LanguageSwitcherComponent } from '../../shared/components/language-switcher/language-switcher.component';
import { LANDING_NAV_GROUPS, landingAccentColor, type LandingNavGroup } from './landing.models';

@Component({
  selector: 'app-landing-header',
  standalone: true,
  imports: [RouterLink, MatButtonModule, MatIconModule, TranslateModule, LanguageSwitcherComponent],
  templateUrl: './landing-header.component.html',
  styleUrl: './landing-header.component.scss',
})
export class LandingHeaderComponent {
  readonly theme = inject(ThemeService);
  scrolled = input(false);

  readonly navGroups = LANDING_NAV_GROUPS;

  /** Mobile dropdown nav (the inline links are hidden below 768px). */
  readonly menuOpen = signal(false);

  /** Desktop "Platform" mega-menu (hover on desktop, click toggle for a11y). */
  readonly platformOpen = signal(false);

  private closeTimer: ReturnType<typeof setTimeout> | null = null;

  groupColor(group: LandingNavGroup): string {
    return landingAccentColor(group.color);
  }

  openPlatform(): void {
    if (this.closeTimer) {
      clearTimeout(this.closeTimer);
      this.closeTimer = null;
    }
    this.platformOpen.set(true);
  }

  /** Small grace delay so moving the cursor into the panel doesn't close it. */
  scheduleClosePlatform(): void {
    if (this.closeTimer) clearTimeout(this.closeTimer);
    this.closeTimer = setTimeout(() => this.platformOpen.set(false), 140);
  }

  togglePlatform(): void {
    this.platformOpen.update((open) => !open);
  }

  toggleMenu(): void {
    this.menuOpen.update((open) => !open);
  }

  scrollTo(id: string): void {
    this.menuOpen.set(false);
    this.platformOpen.set(false);
    document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }
}
