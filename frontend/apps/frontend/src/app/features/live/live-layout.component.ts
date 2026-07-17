import { Component, DestroyRef, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, NavigationEnd, Router, RouterOutlet } from '@angular/router';
import { filter } from 'rxjs/operators';
import { LiveNavComponent } from './live-nav.component';
import { PageHeaderComponent } from '@app/shared/components/page-header/page-header.component';

const LIVE_STATIC_SEGMENTS = new Set(['overview', 'wall', 'playback']);

@Component({
  selector: 'app-live-layout',
  standalone: true,
  imports: [RouterOutlet, LiveNavComponent, PageHeaderComponent],
  templateUrl: './live-layout.component.html',
  styleUrl: './live-layout.component.scss',
})
export class LiveLayoutComponent {
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);
  private readonly destroyRef = inject(DestroyRef);

  /** Hub title hidden on `/app/live/:pipelineId` — stream page has its own header. */
  readonly hideHubHeader = signal(false);
  /** Wider content column for live stream (player uses horizontal space). */
  readonly liveStreamLayout = signal(false);

  constructor() {
    this.syncLayoutFlags();

    this.router.events
      .pipe(
        filter((e): e is NavigationEnd => e instanceof NavigationEnd),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe(() => this.syncLayoutFlags());
  }

  private syncLayoutFlags(): void {
    const stream = this.isLiveStreamRoute();
    this.hideHubHeader.set(stream);
    this.liveStreamLayout.set(stream);
  }

  /** True when the active child is `:pipelineId` (stream), not overview/wall/playback. */
  private isLiveStreamRoute(): boolean {
    if (this.readRouteDataFlag('hideHubHeader') || this.readRouteDataFlag('liveStreamLayout')) {
      return true;
    }
    return this.isLiveStreamUrl(this.router.url);
  }

  private readRouteDataFlag(key: string): boolean {
    let route: ActivatedRoute | null = this.route;
    while (route?.firstChild) {
      route = route.firstChild;
    }
    return route?.snapshot?.data?.[key] === true;
  }

  private isLiveStreamUrl(url: string): boolean {
    const parts = url.split('?')[0].split('/').filter(Boolean);
    if (parts[0] !== 'app' || parts[1] !== 'live' || parts.length !== 3) {
      return false;
    }
    return !LIVE_STATIC_SEGMENTS.has(parts[2]);
  }
}
