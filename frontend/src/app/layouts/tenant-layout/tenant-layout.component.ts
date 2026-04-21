import { Component, computed, inject, signal, OnInit, DestroyRef } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  ChildrenOutletContexts,
  Router,
  RouterLink,
  RouterLinkActive,
  RouterOutlet,
} from '@angular/router';
import { MatSidenavModule } from '@angular/material/sidenav';
import { MatToolbarModule } from '@angular/material/toolbar';
import { MatListModule } from '@angular/material/list';
import { MatIconModule } from '@angular/material/icon';
import { MatButtonModule } from '@angular/material/button';
import { MatBadgeModule } from '@angular/material/badge';
import { MatTooltipModule } from '@angular/material/tooltip';
import { ToastrService } from 'ngx-toastr';
import { TranslateModule } from '@ngx-translate/core';
import { AuthService } from '../../core/services/auth.service';
import { FeatureFlagsService } from '../../core/services/feature-flags.service';
import { EventService } from '../../core/services/event.service';
import { WebSocketService } from '../../core/services/websocket.service';
import { UserResponse } from '../../core/models';
import { routeFadeAnimation } from '../../core/animations/route.animation';

export type TenantNavItem = {
  path: string;
  icon: string;
  labelKey: string;
  badge?: boolean;
  nested?: boolean;
};

export type TenantNavGroup = {
  titleKey: string;
  items: TenantNavItem[];
};

@Component({
  selector: 'app-tenant-layout',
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
    MatBadgeModule,
    MatTooltipModule,
  ],
  templateUrl: './tenant-layout.component.html',
  animations: [routeFadeAnimation],
})
export class TenantLayoutComponent implements OnInit {
  private authService = inject(AuthService);
  private featureFlags = inject(FeatureFlagsService);
  private eventService = inject(EventService);
  private wsService = inject(WebSocketService);
  private toastr = inject(ToastrService);
  private destroyRef = inject(DestroyRef);
  private router = inject(Router);
  private contexts = inject(ChildrenOutletContexts);
  private alertSound: HTMLAudioElement | null = null;

  currentUser = signal<UserResponse | null>(null);
  pendingAlarmCount = signal(0);
  isMobileMenuOpen = signal(false);
  isDesktopCollapsed = signal(false);
  /** Dedupe rapid duplicate WS payloads (same pipeline + time + type). */
  private readonly recentToastKeys: string[] = [];
  private readonly recentToastMax = 64;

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
        { path: '/app/pipelines', icon: 'account_tree', labelKey: 'NAV.PIPELINES' },
      ],
    },
    {
      titleKey: 'TENANT_NAV.GROUP_LIVE_PLAYBACK',
      items: [
        { path: '/app/live', icon: 'live_tv', labelKey: 'NAV.LIVE_MONITOR' },
        { path: '/app/video-wall', icon: 'grid_view', labelKey: 'NAV.VIDEO_WALL' },
        { path: '/app/playback', icon: 'history', labelKey: 'NAV.PLAYBACK' },
        { path: '/app/events', icon: 'notifications', labelKey: 'NAV.EVENTS', badge: true },
      ],
    },
    {
      titleKey: 'TENANT_NAV.GROUP_AI',
      items: [
        { path: '/app/algorithms', icon: 'psychology', labelKey: 'NAV.ALGORITHMS' },
        { path: '/app/ai-studio/playground', icon: 'science', labelKey: 'NAV.AI_STUDIO_PLAYGROUND', nested: true },
        { path: '/app/ai-studio/datasets', icon: 'folder_open', labelKey: 'NAV.AI_STUDIO_DATASETS', nested: true },
        { path: '/app/ai-studio/training', icon: 'model_training', labelKey: 'NAV.AI_STUDIO_TRAINING', nested: true },
        { path: '/app/face-monitor', icon: 'face_retouching_natural', labelKey: 'NAV.FACE_MONITOR' },
      ],
    },
    {
      titleKey: 'TENANT_NAV.GROUP_ORG',
      items: [
        { path: '/app/users', icon: 'people', labelKey: 'NAV.USERS' },
        { path: '/app/settings', icon: 'settings', labelKey: 'NAV.SETTINGS' },
      ],
    },
  ];

  /** โหลดจาก API แล้ว — ถ้ายัง null แสดงเมนูครบจนกว่าจะได้รับค่า (fail-open) */
  private navFlags = signal<Record<string, boolean> | null>(null);

  visibleNavGroups = computed(() => {
    const flags = this.navFlags();
    const hideAiStudio = flags !== null && flags['ENABLE_AI_STUDIO'] === false;
    return this.allNavGroups
      .map((g) => ({
        ...g,
        items: g.items.filter(
          (i) => !hideAiStudio || !i.path.startsWith('/app/ai-studio/'),
        ),
      }))
      .filter((g) => g.items.length > 0);
  });

  ngOnInit(): void {
    this.featureFlags.getFlags().subscribe({
      next: (f) => this.navFlags.set(f),
      error: () => this.navFlags.set(null),
    });

    this.authService.getMe().subscribe({
      next: (user) => this.currentUser.set(user),
    });

    this.eventService.getPendingCount().subscribe({
      next: (res) => this.pendingAlarmCount.set(res.count),
    });

    try {
      this.alertSound = new Audio('assets/sounds/alert.mp3');
      this.alertSound.volume = 0.5;
    } catch {
      /* audio not available */
    }

    this.wsService
      .connectEvents()
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (event) => {
          const eventType = (event['event_type'] as string) || '';
          if (eventType.startsWith('PIPELINE_')) {
            return;
          }

          const status = event['status'] as string;
          if (status && status !== 'pending') return;

          const dedupeKey = `${event['pipeline_id'] ?? ''}|${event['timestamp'] ?? ''}|${eventType}`;
          if (this.recentToastKeys.includes(dedupeKey)) {
            return;
          }
          this.recentToastKeys.push(dedupeKey);
          if (this.recentToastKeys.length > this.recentToastMax) {
            this.recentToastKeys.shift();
          }

          this.pendingAlarmCount.update((c) => c + 1);

          if (this.router.url.includes('/app/video-wall')) {
            return;
          }

          const confidence = event['confidence'] as number;
          const confStr = confidence != null ? ` (${(confidence * 100).toFixed(0)}%)` : '';

          this.toastr.warning(`${eventType || 'Detection'}${confStr}`, 'AI Detection Alert', {
            timeOut: 6000,
            progressBar: true,
          });

          try {
            this.alertSound?.play();
          } catch {
            /* blocked by browser */
          }
        },
      });
  }

  showAiStudioLabel(group: TenantNavGroup, index: number, item: TenantNavItem): boolean {
    return (
      group.titleKey === 'TENANT_NAV.GROUP_AI' &&
      !!item.nested &&
      index > 0 &&
      !group.items[index - 1]!.nested
    );
  }

  getRouteAnimationData() {
    return this.contexts.getContext('primary')?.route?.snapshot?.url;
  }

  logout(): void {
    this.authService.logout();
  }

  toggleSidebar(): void {
    if (window.innerWidth < 768) {
      this.isMobileMenuOpen.update((v) => !v);
    } else {
      this.isDesktopCollapsed.update((v) => !v);
    }
  }

  closeMobileMenu(): void {
    this.isMobileMenuOpen.set(false);
  }
}
