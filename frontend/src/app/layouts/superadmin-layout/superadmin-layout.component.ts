import { Component, inject, signal } from '@angular/core';
import {
  ChildrenOutletContexts,
  RouterLink,
  RouterLinkActive,
  RouterOutlet,
} from '@angular/router';
import { MatSidenavModule } from '@angular/material/sidenav';
import { MatToolbarModule } from '@angular/material/toolbar';
import { MatListModule } from '@angular/material/list';
import { MatIconModule } from '@angular/material/icon';
import { MatButtonModule } from '@angular/material/button';
import { TranslateModule } from '@ngx-translate/core';
import { AuthService } from '../../core/services/auth.service';
import { routeFadeAnimation } from '../../core/animations/route.animation';

export type SuperadminNavItem = {
  path: string;
  icon: string;
  labelKey: string;
};

export type SuperadminNavGroup = {
  titleKey: string;
  items: SuperadminNavItem[];
};

@Component({
  selector: 'app-superadmin-layout',
  standalone: true,
  imports: [
    RouterOutlet,
    RouterLink,
    RouterLinkActive,
    TranslateModule,
    MatSidenavModule,
    MatToolbarModule,
    MatListModule,
    MatIconModule,
    MatButtonModule,
  ],
  templateUrl: './superadmin-layout.component.html',
  animations: [routeFadeAnimation],
})
export class SuperadminLayoutComponent {
  private authService = inject(AuthService);
  private contexts = inject(ChildrenOutletContexts);
  isMobileMenuOpen = signal(false);

  readonly navGroups: SuperadminNavGroup[] = [
    {
      titleKey: 'SUPERADMIN_NAV.GROUP_TENANTS',
      items: [
        { path: '/superadmin/companies', icon: 'business', labelKey: 'SUPERADMIN_NAV.COMPANIES' },
        { path: '/superadmin/users', icon: 'groups', labelKey: 'SUPERADMIN_NAV.ALL_USERS' },
      ],
    },
    {
      titleKey: 'SUPERADMIN_NAV.GROUP_MODELS',
      items: [
        { path: '/superadmin/models', icon: 'model_training', labelKey: 'SUPERADMIN_NAV.AI_MODELS' },
      ],
    },
    {
      titleKey: 'SUPERADMIN_NAV.GROUP_OPS',
      items: [
        { path: '/superadmin/observability', icon: 'monitoring', labelKey: 'SUPERADMIN_NAV.OBSERVABILITY' },
        { path: '/superadmin/logs', icon: 'receipt_long', labelKey: 'SUPERADMIN_NAV.SYSTEM_LOGS' },
        { path: '/superadmin/audit-logs', icon: 'history', labelKey: 'SUPERADMIN_NAV.AUDIT_LOGS' },
        { path: '/superadmin/feature-flags', icon: 'toggle_on', labelKey: 'SUPERADMIN_NAV.FEATURE_FLAGS' },
      ],
    },
  ];

  getRouteAnimationData() {
    return this.contexts.getContext('primary')?.route?.snapshot?.url;
  }

  logout(): void {
    this.authService.logout();
  }

  closeMobileMenu(): void {
    this.isMobileMenuOpen.set(false);
  }
}
