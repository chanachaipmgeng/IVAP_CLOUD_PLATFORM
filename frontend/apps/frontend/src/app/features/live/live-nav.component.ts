import { Component, computed } from '@angular/core';
import { RouterLink, RouterLinkActive } from '@angular/router';
import { MatIconModule } from '@angular/material/icon';
import { TranslateModule } from '@ngx-translate/core';

export interface LiveNavItem {
  /** Absolute app path segments after /app, or a full routerLink array base. */
  link: string | string[];
  labelKey: string;
  icon: string;
  routerLinkActiveOptions?: { exact: boolean };
}

@Component({
  selector: 'app-live-nav',
  standalone: true,
  imports: [RouterLink, RouterLinkActive, MatIconModule, TranslateModule],
  template: `
    <nav
      class="ivap-m3-native ivap-section-rail ivap-panel"
      [attr.aria-label]="'LIVE.NAV_ARIA' | translate"
    >
      <div class="ivap-section-rail__header">
        <div
          class="ivap-section-rail__header-tile ivap-section-rail__header-tile--cyan icon-tile icon-tile--md w-10 h-10 rounded-xl shrink-0"
        >
          <mat-icon>live_tv</mat-icon>
        </div>
        <div class="min-w-0">
          <p class="ivap-section-rail__title">{{ 'LIVE.NAV_TITLE' | translate }}</p>
          <p class="ivap-section-rail__hint">{{ 'LIVE.NAV_HINT' | translate }}</p>
        </div>
      </div>
      <div class="ivap-section-rail__list" role="list">
        @for (item of items(); track item.labelKey) {
          <a
            role="listitem"
            [routerLink]="item.link"
            routerLinkActive="nav-active"
            [routerLinkActiveOptions]="item.routerLinkActiveOptions ?? { exact: true }"
            class="ivap-section-rail__link nav-sidebar-link"
          >
            <mat-icon class="ivap-section-rail__icon" aria-hidden="true">{{ item.icon }}</mat-icon>
            <span class="ivap-section-rail__label">{{ item.labelKey | translate }}</span>
          </a>
        }
      </div>
    </nav>
  `,
})
export class LiveNavComponent {
  readonly items = computed<LiveNavItem[]>(() => [
    {
      link: '/app/command-center/wall',
      labelKey: 'NAV.VIDEO_WALL',
      icon: 'grid_view',
      routerLinkActiveOptions: { exact: true },
    },
    {
      link: '/app/live/playback',
      labelKey: 'NAV.PLAYBACK',
      icon: 'history',
      routerLinkActiveOptions: { exact: true },
    },
    {
      link: '/app/command-center/map',
      labelKey: 'NAV.COMMAND_CENTER',
      icon: 'map',
      routerLinkActiveOptions: { exact: false },
    },
  ]);
}
