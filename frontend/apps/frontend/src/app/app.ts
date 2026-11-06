import { Component, inject, OnInit } from '@angular/core';
import { RouterOutlet } from '@angular/router';
import { TranslateService } from '@ngx-translate/core';
import { ThemeService } from './core/services/theme.service';
import { SessionTimeoutService } from './core/services/session-timeout.service';
import { TokenRefreshService } from './core/services/token-refresh.service';
import { TokenService } from './core/services/token.service';
import { SessionPolicyService } from './core/services/session-policy.service';
import { PwaService } from './core/services/pwa.service';
import { OfflineBannerComponent } from './shared/components/offline-banner/offline-banner.component';

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [RouterOutlet, OfflineBannerComponent],
  template: `
    <router-outlet />
    <app-offline-banner />
  `,
})
export class App implements OnInit {
  private translate = inject(TranslateService);
  private theme = inject(ThemeService);
  private sessionTimeout = inject(SessionTimeoutService);
  private tokenRefresh = inject(TokenRefreshService);
  private tokenService = inject(TokenService);
  private sessionPolicy = inject(SessionPolicyService);
  private pwa = inject(PwaService);

  ngOnInit(): void {
    this.theme.initFromStorage();
    this.translate.addLangs(['en', 'th']);
    this.translate.setFallbackLang('th');

    const savedLang = localStorage.getItem('lang') === 'en' ? 'en' : 'th';
    this.translate.use(savedLang);
    // WCAG 3.1.1 (Language of Page): keep <html lang> matching what actually
    // renders. The app defaults to Thai, so a stale lang="en" mislabels the page
    // for screen readers. Sync now and on every language switch.
    document.documentElement.lang = savedLang;
    this.translate.onLangChange.subscribe((event) => {
      document.documentElement.lang = event.lang;
    });

    try {
      sessionStorage.removeItem('ivap_chunk_reload_attempted');
    } catch {
      /* private mode */
    }

    document.documentElement.classList.add('ivap-brand-motion');

    this.sessionTimeout.startTracking();
    if (this.tokenService.isAuthenticated()) {
      this.sessionPolicy.refresh().subscribe();
      this.tokenRefresh.start();
    }

    void this.pwa.bootstrap();
  }
}
