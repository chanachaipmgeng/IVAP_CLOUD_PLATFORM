import { Component, DestroyRef, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { NavigationEnd, Router, RouterLink } from '@angular/router';
import { filter } from 'rxjs/operators';
import { TranslateModule } from '@ngx-translate/core';
import { MatIconModule } from '@angular/material/icon';

export interface BreadcrumbItem { labelKey: string; link: string | null }

const UUID_RE =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

@Component({
  selector: 'app-breadcrumb',
  standalone: true,
  imports: [RouterLink, TranslateModule, MatIconModule],
  template: `
    @if (items().length > 0) {
      <nav
        class="flex items-center gap-0.5 text-[11px] sm:text-xs flex-wrap min-w-0 py-0.5"
        style="color: var(--mat-sys-on-surface-variant);"
        [attr.aria-label]="'BREADCRUMB.ARIA' | translate"
      >
        @for (c of items(); track $index; let last = $last) {
          @if (c.link && !last) {
            <a
              [routerLink]="c.link"
              class="hover:underline shrink-0 font-medium"
              style="color: var(--mat-sys-primary);"
              >{{ c.labelKey | translate }}</a
            >
            <mat-icon class="!w-3 !h-3 !text-[14px] shrink-0 opacity-70" style="color: var(--mat-sys-on-surface-variant);">chevron_right</mat-icon>
          } @else {
            <span
              class="truncate max-w-[160px] sm:max-w-[280px] font-medium"
              [style.color]="last ? 'var(--mat-sys-on-surface)' : 'var(--mat-sys-on-surface-variant)'"
              >{{ c.labelKey | translate }}</span
            >
            @if (!last) {
              <mat-icon class="!w-3 !h-3 !text-[14px] shrink-0 opacity-70">chevron_right</mat-icon>
            }
          }
        }
      </nav>
    }
  `,
})
export class AppBreadcrumbComponent {
  private router = inject(Router);
  private destroyRef = inject(DestroyRef);

  items = signal<BreadcrumbItem[]>([]);

  private readonly tenantSeg: Record<string, string> = {
    dashboard: 'NAV.DASHBOARD',
    analytics: 'NAV.ANALYTICS',
    locations: 'NAV.LOCATIONS',
    map: 'BREADCRUMB.FLOOR_PLAN',
    cameras: 'NAV.CAMERAS',
    pipelines: 'NAV.PIPELINES',
    algorithms: 'NAV.ALGORITHMS',
    events: 'NAV.EVENTS',
    company: 'NAV.COMPANY',
    users: 'NAV.USERS',
    face: 'BREADCRUMB.FACE_ENROLL',
    settings: 'NAV.SETTINGS',
    ingest: 'BREADCRUMB.BROWSER_INGEST',
    'face-monitor': 'NAV.FACE_MONITOR',
    live: 'NAV.LIVE_MONITOR',
    'ai-models': 'NAV.AI_MODELS',
    'ai-studio': 'TENANT_NAV.AI_STUDIO_LABEL',
    playground: 'NAV.AI_STUDIO_PLAYGROUND',
    datasets: 'NAV.AI_STUDIO_DATASETS',
    training: 'NAV.AI_STUDIO_TRAINING',
  };

  private readonly aiStudioSubSeg: Record<string, string> = {
    playground: 'NAV.AI_STUDIO_PLAYGROUND',
    datasets: 'NAV.AI_STUDIO_DATASETS',
    training: 'NAV.AI_STUDIO_TRAINING',
    compare: 'NAV.AI_STUDIO_COMPARE',
    'drift-alerts': 'NAV.DRIFT_ALERTS',
    annotate: 'BREADCRUMB.ANNOTATE',
  };

  private readonly liveSubSeg: Record<string, string> = {
    wall: 'NAV.VIDEO_WALL',
    playback: 'NAV.PLAYBACK',
  };

  private readonly camerasSubSeg: Record<string, string> = {
    list: 'CAMERAS.NAV_LIST',
    health: 'NAV.CAMERA_HEALTH',
  };

  private readonly settingsSubSeg: Record<string, string> = {
    company: 'SETTINGS.COMPANY_TAB',
    notifications: 'SETTINGS.NOTIFICATIONS',
    ai: 'SETTINGS.AI_THRESHOLDS',
    security: 'SETTINGS.SECURITY_TAB',
    worker: 'SETTINGS.WORKER_INFERENCE_TAB',
    enterprise: 'ENTERPRISE.SETTINGS_TAB',
    'api-keys': 'SETTINGS.API_KEYS_TAB',
    'data-exports': 'SETTINGS.DATA_EXPORTS_TAB',
    'delivery-logs': 'SETTINGS.DELIVERY_LOGS_TAB',
    integration: 'SETTINGS.INTEGRATION_TAB',
  };

  private readonly superSeg: Record<string, string> = {
    companies: 'SUPERADMIN_NAV.COMPANIES',
    models: 'SUPERADMIN_NAV.AI_MODELS',
    users: 'SUPERADMIN_NAV.ALL_USERS',
    observability: 'SUPERADMIN_NAV.OBSERVABILITY',
    logs: 'SUPERADMIN_NAV.SYSTEM_LOGS',
    'audit-logs': 'SUPERADMIN_NAV.AUDIT_LOGS',
    'feature-flags': 'SUPERADMIN_NAV.FEATURE_FLAGS',
  };

  constructor() {
    this.router.events
      .pipe(
        filter((e): e is NavigationEnd => e instanceof NavigationEnd),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe(() => this.rebuild());
    this.rebuild();
  }

  private rebuild(): void {
    const path = this.router.url.split('?')[0];
    if (path === '/login' || path.startsWith('/error')) {
      this.items.set([]);
      return;
    }
    if (path.startsWith('/app')) {
      this.items.set(this.tenantCrumbs(path));
      return;
    }
    if (path.startsWith('/superadmin')) {
      this.items.set(this.superadminCrumbs(path));
      return;
    }
    this.items.set([]);
  }

  private tenantCrumbs(path: string): BreadcrumbItem[] {
    const c: BreadcrumbItem[] = [{ labelKey: 'BREADCRUMB.TENANT_APP', link: '/app/dashboard' }];
    const parts = path.split('/').filter(Boolean);
    if (parts[0] !== 'app') return c;
    let buildPath = '/app';
    let afterSettings = false;
    let afterAiStudio = false;
    let afterLive = false;
    let afterCameras = false;
    for (let i = 1; i < parts.length; i++) {
      const seg = parts[i];
      if (!seg) continue;
      if (UUID_RE.test(seg)) {
        buildPath += `/${seg}`;
        continue;
      }
      const labelKey = afterSettings
        ? this.settingsSubSeg[seg]
        : afterAiStudio
          ? this.aiStudioSubSeg[seg]
          : afterLive
            ? this.liveSubSeg[seg]
            : afterCameras
              ? this.camerasSubSeg[seg]
              : this.tenantSeg[seg];
      if (!labelKey) continue;
      buildPath += `/${seg}`;
      const isLast = i === parts.length - 1;
      let link: string | null = isLast ? null : buildPath;
      if (seg === 'settings' && !isLast) {
        link = '/app/settings';
        afterSettings = true;
      } else if (seg === 'ai-studio' && !isLast) {
        link = '/app/ai-studio';
        afterAiStudio = true;
      } else if (seg === 'live' && !isLast) {
        link = '/app/live';
        afterLive = true;
      } else if (seg === 'cameras' && !isLast && parts[i + 1] !== 'ingest') {
        link = '/app/cameras';
        afterCameras = true;
      }
      if (seg === 'settings') {
        afterSettings = true;
      }
      if (seg === 'ai-studio') {
        afterAiStudio = true;
      }
      if (seg === 'live') {
        afterLive = true;
      }
      if (seg === 'cameras') {
        afterCameras = true;
      }
      c.push({ labelKey, link });
    }
    return c;
  }

  private superadminCrumbs(path: string): BreadcrumbItem[] {
    const c: BreadcrumbItem[] = [{ labelKey: 'BREADCRUMB.SUPERADMIN', link: '/superadmin/companies' }];
    const parts = path.split('/').filter(Boolean);
    if (parts[0] !== 'superadmin') return c;
    let buildPath = '/superadmin';
    for (let i = 1; i < parts.length; i++) {
      const seg = parts[i];
      if (!seg) continue;
      const labelKey = this.superSeg[seg];
      if (!labelKey) continue;
      buildPath += `/${seg}`;
      const isLast = i === parts.length - 1;
      c.push({ labelKey, link: isLast ? null : buildPath });
    }
    return c;
  }
}
