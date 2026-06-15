import { Component, computed } from '@angular/core';
import { RouterLink, RouterLinkActive } from '@angular/router';
import { MatIconModule } from '@angular/material/icon';
import { TranslateModule } from '@ngx-translate/core';

export interface SuperadminOpsNavItem {
  path: string;
  labelKey: string;
  icon: string;
}

@Component({
  selector: 'app-superadmin-ops-nav',
  standalone: true,
  imports: [RouterLink, RouterLinkActive, MatIconModule, TranslateModule],
  template: `
    <nav
      class="ivap-m3-native ivap-section-rail ivap-panel"
      [attr.aria-label]="'SUPERADMIN_OPS.NAV_ARIA' | translate"
    >
      <div class="ivap-section-rail__header">
        <div
          class="ivap-section-rail__header-tile ivap-section-rail__header-tile--purple icon-tile icon-tile--md w-10 h-10 rounded-xl shrink-0"
        >
          <mat-icon>monitoring</mat-icon>
        </div>
        <div class="min-w-0">
          <p class="ivap-section-rail__title">{{ 'SUPERADMIN_OPS.NAV_TITLE' | translate }}</p>
          <p class="ivap-section-rail__hint">{{ 'SUPERADMIN_OPS.NAV_HINT' | translate }}</p>
        </div>
      </div>
      <div class="ivap-section-rail__list" role="list">
        @for (item of items(); track item.path) {
          <a
            role="listitem"
            [routerLink]="['/superadmin', item.path]"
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
export class SuperadminOpsNavComponent {
  readonly items = computed<SuperadminOpsNavItem[]>(() => [
    { path: 'observability', labelKey: 'SUPERADMIN_NAV.OBSERVABILITY', icon: 'insights' },
    { path: 'logs', labelKey: 'SUPERADMIN_NAV.SYSTEM_LOGS', icon: 'article' },
    { path: 'audit-logs', labelKey: 'SUPERADMIN_NAV.AUDIT_LOGS', icon: 'history' },
    { path: 'feature-flags', labelKey: 'SUPERADMIN_NAV.FEATURE_FLAGS', icon: 'toggle_on' },
  ]);
}
