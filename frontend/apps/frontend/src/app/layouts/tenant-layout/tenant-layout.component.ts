import { Component, computed, HostListener, inject, signal, OnInit, DestroyRef } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { NavigationEnd, Router, RouterLink, RouterOutlet } from '@angular/router';
import { filter } from 'rxjs';
import { MatSidenavModule } from '@angular/material/sidenav';
import { MatToolbarModule } from '@angular/material/toolbar';
import { MatListModule } from '@angular/material/list';
import { MatIconModule } from '@angular/material/icon';
import { MatButtonModule } from '@angular/material/button';
import { MatBadgeModule } from '@angular/material/badge';
import { MatTooltipModule } from '@angular/material/tooltip';
import { MatMenuModule } from '@angular/material/menu';
import { BreakpointObserver } from '@angular/cdk/layout';
import { TranslateModule } from '@ngx-translate/core';
import { AuthService } from '../../core/services/auth.service';
import { FeatureFlagsService } from '../../core/services/feature-flags.service';
import { RbacService } from '../../core/services/rbac.service';
import { EventService } from '../../core/services/event.service';
import { DetectionAlertService } from '../../core/services/detection-alert.service';
import { UiPrefsService } from '../../core/services/ui-prefs.service';
import { UserResponse } from '../../core/models';
import { routeFadeAnimation } from '../../core/animations/route.animation';
import { injectRouteAnimationState } from '../../core/animations/route-animation-state';
import { ThemeService } from '../../core/services/theme.service';
import { AppBreadcrumbComponent } from '../../shared/components/app-breadcrumb/app-breadcrumb.component';
import { CommandPaletteComponent } from '../../shared/components/command-palette/command-palette.component';
import { NotificationDrawerComponent } from '../../shared/components/notification-drawer/notification-drawer.component';
import { LanguageSwitcherComponent } from '../../shared/components/language-switcher/language-switcher.component';
import { OfflineBannerComponent } from '../../shared/components/offline-banner/offline-banner.component';
import { AuroraBackdropComponent } from '../../shared/components/aurora-backdrop/aurora-backdrop.component';
import { isLiveHubSectionUrl, isLivePipelineStreamUrl } from '../../core/utils/live-route-url';
import { TenantCompanyProfileService } from '../../core/services/tenant-company-profile.service';
import { resolveApiMediaUrl } from '../../core/utils/api-media-url';
import { IvapPageContentScrollDirective } from '../../shared/directives/ivap-page-content-scroll.directive';

export interface TenantNavItem {
  path: string;
  icon: string;
  labelKey: string;
  badge?: boolean;
  nested?: boolean;
  /** When true, `routerLinkActive` only matches this path exactly (e.g. settings overview). */
  exact?: boolean;
}

export interface TenantNavGroup {
  titleKey: string;
  items: TenantNavItem[];
}

@Component({
  selector: 'app-tenant-layout',
  standalone: true,
  imports: [
    RouterOutlet,
    RouterLink,
    TranslateModule,
    MatSidenavModule,
    MatToolbarModule,
    MatListModule,
    MatIconModule,
    MatButtonModule,
    MatBadgeModule,
    MatTooltipModule,
    MatMenuModule,
    AppBreadcrumbComponent,
    CommandPaletteComponent,
    NotificationDrawerComponent,
    LanguageSwitcherComponent,
    OfflineBannerComponent,
    AuroraBackdropComponent,
    IvapPageContentScrollDirective,
  ],
  templateUrl: './tenant-layout.component.html',
  animations: [routeFadeAnimation],
})
export class TenantLayoutComponent implements OnInit {
  private authService = inject(AuthService);
  readonly companyProfile = inject(TenantCompanyProfileService);
  private featureFlags = inject(FeatureFlagsService);
  private rbac = inject(RbacService);
  private eventService = inject(EventService);
  private destroyRef = inject(DestroyRef);
  private router = inject(Router);
  readonly routeAnimationState = injectRouteAnimationState();
  detectionAlert = inject(DetectionAlertService);
  readonly theme = inject(ThemeService);
  readonly uiPrefs = inject(UiPrefsService);
  private breakpointObserver = inject(BreakpointObserver);

  /** Persisted across sessions so power users keep their preferred sidebar state. */
  private static readonly DESKTOP_COLLAPSED_KEY = 'ivap.layout.sidebarCollapsed';

  currentUser = signal<UserResponse | null>(null);
  isMobileMenuOpen = signal(false);
  isDesktopCollapsed = signal<boolean>(this.readPersistedCollapsed());
  /** True when viewport is below the medium (md) breakpoint. */
  private static readonly MOBILE_MEDIA_QUERY = '(max-width: 767.98px)';
  private isMobile = signal(this.readMobileViewport());

  private readMobileViewport(): boolean {
    if (typeof window === 'undefined') return false;
    return window.matchMedia(TenantLayoutComponent.MOBILE_MEDIA_QUERY).matches;
  }

  private isMobileViewport(): boolean {
    return this.isMobile() || this.readMobileViewport();
  }

  commandPaletteOpen = signal(false);
  notificationsOpen = signal(false);

  /** Current URL for sidebar active state (pipeline stream → highlight Pipelines). */
  private readonly navUrl = signal(this.router.url);

  isNavItemActive(item: TenantNavItem): boolean {
    const path = this.navUrl().split('?')[0];
    if (isLivePipelineStreamUrl(path)) {
      return item.path === '/app/pipelines';
    }
    if (item.path === '/app/live') {
      return isLiveHubSectionUrl(path);
    }
    if (item.exact) {
      return path === item.path;
    }
    return path === item.path || path.startsWith(`${item.path}/`);
  }

  /** Track sequential "g d" / "g e" / "g c" navigation shortcuts. */
  private lastShortcutKey: string | null = null;
  private lastShortcutAt = 0;

  private readonly allNavGroups: TenantNavGroup[] = [
    {
      titleKey: 'TENANT_NAV.GROUP_OVERVIEW',
      items: [
        { path: '/app/dashboard', icon: 'dashboard', labelKey: 'NAV.DASHBOARD' },
        { path: '/app/analytics', icon: 'insights', labelKey: 'NAV.ANALYTICS' },
      ],
    },
    {
      titleKey: 'TENANT_NAV.GROUP_STRUCTURE',
      items: [
        { path: '/app/locations', icon: 'location_on', labelKey: 'NAV.LOCATIONS' },
        { path: '/app/cameras', icon: 'videocam', labelKey: 'NAV.CAMERAS' },
      ],
    },
    {
      titleKey: 'TENANT_NAV.GROUP_LIVE_PLAYBACK',
      items: [
        { path: '/app/pipelines', icon: 'account_tree', labelKey: 'NAV.PIPELINES' },
        { path: '/app/live', icon: 'live_tv', labelKey: 'NAV.LIVE_MONITOR', exact: true },
        { path: '/app/command-center', icon: 'map', labelKey: 'NAV.COMMAND_CENTER' },
        { path: '/app/events', icon: 'notifications', labelKey: 'NAV.EVENTS', badge: true },
      ],
    },
    {
      titleKey: 'TENANT_NAV.GROUP_AI',
      items: [
        { path: '/app/ai-models', icon: 'model_training', labelKey: 'NAV.AI_MODELS' },
        { path: '/app/algorithms', icon: 'psychology', labelKey: 'NAV.ALGORITHMS' },
        { path: '/app/ai-studio', icon: 'science', labelKey: 'TENANT_NAV.AI_STUDIO_LABEL' },
        { path: '/app/face-monitor', icon: 'face_retouching_natural', labelKey: 'NAV.FACE_MONITOR' },
      ],
    },
    {
      titleKey: 'TENANT_NAV.GROUP_ORG',
      items: [
        { path: '/app/company', icon: 'business', labelKey: 'NAV.COMPANY' },
        { path: '/app/users', icon: 'people', labelKey: 'NAV.USERS' },
        { path: '/app/settings', icon: 'settings', labelKey: 'NAV.SETTINGS', exact: true },
      ],
    },
  ];

  /** โหลดจาก API แล้ว — ถ้ายัง null แสดงเมนูครบจนกว่าจะได้รับค่า (fail-open) */
  private navFlags = signal<Record<string, boolean> | null>(null);

  visibleNavGroups = computed(() => {
    const flags = this.navFlags();
    const hideAiStudio = flags !== null && flags['ENABLE_AI_STUDIO'] === false;
    // Touch RBAC snapshot so nav updates after ``/enterprise/rbac/me`` loads.
    this.rbac.me();
    const canManageModels = this.rbac.hasPermission('models:read');
    const canManageUsers = this.rbac.hasPermission('users:read');
    const canViewCompany =
      this.rbac.hasPermission('settings:read') || this.rbac.hasPermission('settings:write');
      
    const user = this.currentUser();
    const isPpeStarter = user?.plan_tier === 'ppe_starter';

    return this.allNavGroups
      .map((g) => ({
        ...g,
        items: g.items.filter((i) => {
          if (hideAiStudio && (i.path === '/app/ai-studio' || i.path.startsWith('/app/ai-studio/'))) {
            return false;
          }
          if (isPpeStarter) {
            const advancedPaths = ['/app/ai-studio', '/app/ai-models', '/app/algorithms', '/app/face-monitor'];
            if (advancedPaths.some(p => i.path === p || i.path.startsWith(p + '/'))) {
              return false;
            }
          }
          if (i.path === '/app/ai-models' && !canManageModels) return false;
          if (i.path === '/app/users' && !canManageUsers) return false;
          if (i.path === '/app/company' && !canViewCompany) return false;
          return true;
        }),
      }))
      .filter((g) => g.items.length > 0);
  });

  ngOnInit(): void {
    this.navUrl.set(this.router.url);
    this.router.events
      .pipe(
        filter((e): e is NavigationEnd => e instanceof NavigationEnd),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe((e) => this.navUrl.set(e.urlAfterRedirects));

    this.featureFlags.getFlags().subscribe({
      next: (f) => this.navFlags.set(f),
      error: () => this.navFlags.set(null),
    });

    this.authService.getMe().subscribe({
      next: (user) => this.currentUser.set(user),
    });

    this.companyProfile.load().subscribe({ error: () => undefined });

    this.rbac.refresh().subscribe();

    // Initialize global detection alert service
    this.detectionAlert.init();

    // Track mobile vs desktop via the CDK so we don't have to listen to window resize manually.
    this.breakpointObserver
      .observe([TenantLayoutComponent.MOBILE_MEDIA_QUERY])
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe((state) => {
        this.isMobile.set(state.matches);
        if (state.matches) {
          // Auto-close any opened drawer when shrinking below md so it doesn't stay on top of content.
          this.isMobileMenuOpen.set(false);
        }
      });
  }

  private readPersistedCollapsed(): boolean {
    try {
      return localStorage.getItem(TenantLayoutComponent.DESKTOP_COLLAPSED_KEY) === '1';
    } catch {
      return false;
    }
  }

  private persistCollapsed(value: boolean): void {
    try {
      localStorage.setItem(TenantLayoutComponent.DESKTOP_COLLAPSED_KEY, value ? '1' : '0');
    } catch {
      /* localStorage is unavailable (private mode / storage policy) — fall back to in-memory only. */
    }
  }

  companyLogoUrl(): string | null {
    return resolveApiMediaUrl(this.companyProfile.profile()?.logo_url);
  }

  companyDisplayName(): string {
    return this.companyProfile.profile()?.name?.trim() || 'IVAP VISION';
  }

  logout(): void {
    this.companyProfile.clear();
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

  openCommandPalette(): void {
    this.commandPaletteOpen.set(true);
  }

  closeCommandPalette(): void {
    this.commandPaletteOpen.set(false);
  }

  openNotifications(): void {
    this.notificationsOpen.set(true);
  }

  closeNotifications(): void {
    this.notificationsOpen.set(false);
  }

  toggleDensity(): void {
    this.uiPrefs.toggleDensity();
  }

  /**
   * Global keyboard shortcuts:
   *  - Cmd/Ctrl + K → open command palette
   *  - g d / g e / g c → go to Dashboard / Events / Cameras
   *  - ? → open command palette (help-like)
   * Disabled while typing in inputs / contenteditable.
   */
  @HostListener('document:keydown', ['$event'])
  onGlobalKey(ev: KeyboardEvent): void {
    if (ev.defaultPrevented) return;
    const target = ev.target as HTMLElement | null;
    if (target) {
      const tag = (target.tagName || '').toUpperCase();
      if (['INPUT', 'TEXTAREA', 'SELECT'].includes(tag) || target.isContentEditable) return;
    }

    if ((ev.metaKey || ev.ctrlKey) && ev.key.toLowerCase() === 'k') {
      ev.preventDefault();
      this.commandPaletteOpen.update((v) => !v);
      return;
    }
    if (ev.key === '?' && !ev.metaKey && !ev.ctrlKey) {
      ev.preventDefault();
      this.commandPaletteOpen.set(true);
      return;
    }

    // Sequential `g <letter>` shortcuts.
    const now = Date.now();
    const within = now - this.lastShortcutAt < 1200;
    if (this.lastShortcutKey === 'g' && within) {
      if (ev.key === 'd') {
        ev.preventDefault();
        void this.router.navigate(['/app/dashboard']);
      } else if (ev.key === 'e') {
        ev.preventDefault();
        void this.router.navigate(['/app/events']);
      } else if (ev.key === 'c') {
        ev.preventDefault();
        void this.router.navigate(['/app/cameras']);
      }
      this.lastShortcutKey = null;
      this.lastShortcutAt = 0;
      return;
    }
    if (ev.key === 'g') {
      this.lastShortcutKey = 'g';
      this.lastShortcutAt = now;
    } else {
      this.lastShortcutKey = null;
    }
  }
}
