import { Component, computed } from '@angular/core';
import { RouterLink, RouterLinkActive } from '@angular/router';
import { MatIconModule } from '@angular/material/icon';
import { TranslateModule } from '@ngx-translate/core';

export interface CamerasNavItem {
  path: string;
  labelKey: string;
  icon: string;
}

@Component({
  selector: 'app-cameras-nav',
  standalone: true,
  imports: [RouterLink, RouterLinkActive, MatIconModule, TranslateModule],
  template: `
    <nav
      class="ivap-m3-native ivap-section-rail ivap-panel"
      [attr.aria-label]="'CAMERAS.NAV_ARIA' | translate"
    >
      <div class="ivap-section-rail__header">
        <div
          class="ivap-section-rail__header-tile ivap-section-rail__header-tile--cyan icon-tile icon-tile--md w-10 h-10 rounded-xl shrink-0"
        >
          <mat-icon>videocam</mat-icon>
        </div>
        <div class="min-w-0">
          <p class="ivap-section-rail__title">{{ 'CAMERAS.NAV_TITLE' | translate }}</p>
          <p class="ivap-section-rail__hint">{{ 'CAMERAS.NAV_HINT' | translate }}</p>
        </div>
      </div>
      <div class="ivap-section-rail__list" role="list">
        @for (item of items(); track item.path) {
          <a
            role="listitem"
            [routerLink]="['/app/cameras', item.path]"
            routerLinkActive="nav-active"
            [routerLinkActiveOptions]="{ exact: true }"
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
export class CamerasNavComponent {
  readonly items = computed<CamerasNavItem[]>(() => [
    { path: 'list', labelKey: 'CAMERAS.NAV_LIST', icon: 'videocam' },
    { path: 'health', labelKey: 'NAV.CAMERA_HEALTH', icon: 'monitor_heart' },
  ]);
}
