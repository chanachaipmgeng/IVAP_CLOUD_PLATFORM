import { isPlatformBrowser } from '@angular/common';
import { DestroyRef, Directive, ElementRef, inject, PLATFORM_ID } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { NavigationEnd, NavigationStart, Router } from '@angular/router';
import { filter } from 'rxjs';

/** Scrolls the app shell content pane to top when the primary route path changes. */
@Directive({
  selector: '[ivapPageContent]',
  standalone: true,
})
export class IvapPageContentScrollDirective {
  private readonly el = inject(ElementRef<HTMLElement>);
  private readonly router = inject(Router);
  private readonly destroyRef = inject(DestroyRef);
  private readonly platformId = inject(PLATFORM_ID);

  private lastPath = '';

  constructor() {
    if (!isPlatformBrowser(this.platformId)) {
      return;
    }

    this.lastPath = this.routePath(this.router.url);

    this.router.events
      .pipe(
        filter(
          (e): e is NavigationStart | NavigationEnd =>
            e instanceof NavigationStart || e instanceof NavigationEnd,
        ),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe((e) => {
        const path =
          e instanceof NavigationEnd
            ? this.routePath(e.urlAfterRedirects)
            : this.routePath(e.url);

        if (path === this.lastPath) {
          return;
        }

        if (e instanceof NavigationStart) {
          this.scrollToTop();
          return;
        }

        this.lastPath = path;
        this.scrollToTop();
      });
  }

  private routePath(url: string): string {
    return url.split('?')[0].split('#')[0];
  }

  private scrollToTop(): void {
    const host = this.el.nativeElement;
    host.scrollTop = 0;
    host.scrollLeft = 0;
  }
}
