import { Component, inject, OnInit } from '@angular/core';
import { RouterOutlet } from '@angular/router';
import { TranslateService } from '@ngx-translate/core';
import { ThemeService } from './core/services/theme.service';
import { SessionTimeoutService } from './core/services/session-timeout.service';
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

  ngOnInit(): void {
    this.theme.initFromStorage();
    this.translate.addLangs(['en', 'th']);
    this.translate.setFallbackLang('th');

    const savedLang = localStorage.getItem('lang');
    this.translate.use(savedLang || 'th');

    try {
      sessionStorage.removeItem('ivap_chunk_reload_attempted');
    } catch {
      /* private mode */
    }

    this.sessionTimeout.startTracking();
  }
}
