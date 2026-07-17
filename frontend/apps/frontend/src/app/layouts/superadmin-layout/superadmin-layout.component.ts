import { Component, DestroyRef, inject, OnInit, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { MatSidenavModule } from '@angular/material/sidenav';
import { MatToolbarModule } from '@angular/material/toolbar';
import { MatListModule } from '@angular/material/list';
import { MatIconModule } from '@angular/material/icon';
import { MatButtonModule } from '@angular/material/button';
import { MatTooltipModule } from '@angular/material/tooltip';
import { BreakpointObserver } from '@angular/cdk/layout';
import { TranslateModule } from '@ngx-translate/core';
import { AuthService } from '../../core/services/auth.service';
import { ThemeService } from '../../core/services/theme.service';
import { routeFadeAnimation } from '../../core/animations/route.animation';
import { injectRouteAnimationState } from '../../core/animations/route-animation-state';
import { AppBreadcrumbComponent } from '../../shared/components/app-breadcrumb/app-breadcrumb.component';
import { LanguageSwitcherComponent } from '../../shared/components/language-switcher/language-switcher.component';
import { OfflineBannerComponent } from '../../shared/components/offline-banner/offline-banner.component';
import { AuroraBackdropComponent } from '../../shared/components/aurora-backdrop/aurora-backdrop.component';
import { IvapPageContentScrollDirective } from '../../shared/directives/ivap-page-content-scroll.directive';

export interface SuperadminNavItem {
  path: string;
  icon: string;
  labelKey: string;
}

export interface SuperadminNavGroup {
  titleKey: string;
  items: SuperadminNavItem[];
}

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
    MatTooltipModule,
    AppBreadcrumbComponent,
    LanguageSwitcherComponent,
    OfflineBannerComponent,
    AuroraBackdropComponent,
    IvapPageContentScrollDirective,
  ],
  templateUrl: './superadmin-layout.component.html',
  animations: [routeFadeAnimation],
})
export class SuperadminLayoutComponent implements OnInit {
  private authService = inject(AuthService);
  readonly routeAnimationState = injectRouteAnimationState();
  private breakpointObserver = inject(BreakpointObserver);
  private destroyRef = inject(DestroyRef);
  readonly theme = inject(ThemeService);

  /** Persisted across sessions so power users keep their preferred sidebar state. */
  private static readonly DESKTOP_COLLAPSED_KEY = 'ivap.superadmin.sidebarCollapsed';

  isMobileMenuOpen = signal(false);
  isDesktopCollapsed = signal<boolean>(this.readPersistedCollapsed());
  private static readonly MOBILE_MEDIA_QUERY = '(max-width: 767.98px)';
  private isMobile = signal(this.readMobileViewport());

  private readMobileViewport(): boolean {
    if (typeof window === 'undefined') return false;
    return window.matchMedia(SuperadminLayoutComponent.MOBILE_MEDIA_QUERY).matches;
  }

  private isMobileViewport(): boolean {
    return this.isMobile() || this.readMobileViewport();
  }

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
        {
          path: '/superadmin/observability',
          icon: 'monitoring',
          labelKey: 'SUPERADMIN_OPS.NAV_TITLE',
        },
        {
          path: '/superadmin/docs',
          icon: 'menu_book',
          labelKey: 'DOCS_HUB.TITLE',
        },
      ],
    },
  ];

  ngOnInit(): void {
    // Track mobile vs desktop via the CDK BreakpointObserver (same as tenant layout)
    this.breakpointObserver
      .observe([SuperadminLayoutComponent.MOBILE_MEDIA_QUERY])
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe((state) => {
        this.isMobile.set(state.matches);
        if (state.matches) {
          this.isMobileMenuOpen.set(false);
        }
      });
  }

  private readPersistedCollapsed(): boolean {
    try {
      return localStorage.getItem(SuperadminLayoutComponent.DESKTOP_COLLAPSED_KEY) === '1';
    } catch {
      return false;
    }
  }

  private persistCollapsed(value: boolean): void {
    try {
      localStorage.setItem(SuperadminLayoutComponent.DESKTOP_COLLAPSED_KEY, value ? '1' : '0');
    } catch {
      /* localStorage is unavailable — in-memory only. */
    }
  }

  logout(): void {
    this.authService.logout();
  }

  toggleSidebar(): void {
    if (this.isMobileViewport()) {
      this.isMobileMenuOpen.update((v) => !v);
      return;
    }
    this.isDesktopCollapsed.update((v) => {
      const next = !v;
      this.persistCollapsed(next);
      return next;
    });
  }

  closeMobileMenu(): void {
    this.isMobileMenuOpen.set(false);
  }
}
