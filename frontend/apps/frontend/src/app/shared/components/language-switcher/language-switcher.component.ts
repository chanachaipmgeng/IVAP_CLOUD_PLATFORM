import { Component, inject, input, OnInit, signal } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatMenuModule } from '@angular/material/menu';
import { MatTooltipModule } from '@angular/material/tooltip';
import { TranslateModule, TranslateService } from '@ngx-translate/core';

export type AppLanguage = 'en' | 'th';

/**
 * Language toggle (EN / TH) — same UX as login `app-auth-toolbar`.
 * Persists choice to `localStorage` key `lang` (read on app bootstrap in `app.ts`).
 */
@Component({
  selector: 'app-language-switcher',
  standalone: true,
  imports: [MatButtonModule, MatIconModule, MatMenuModule, MatTooltipModule, TranslateModule],
  templateUrl: './language-switcher.component.html',
  styleUrl: './language-switcher.component.scss',
})
export class LanguageSwitcherComponent implements OnInit {
  private translate = inject(TranslateService);

  /** `pill` matches login toolbar; `icon` uses mat-icon-button in dense headers. */
  variant = input<'pill' | 'icon'>('pill');

  currentLang = signal<AppLanguage>('th');

  ngOnInit(): void {
    const lang = (this.translate.currentLang || this.translate.getFallbackLang() || 'th') as AppLanguage;
    this.currentLang.set(lang === 'en' ? 'en' : 'th');
  }

  setLang(lang: AppLanguage): void {
    this.translate.use(lang);
    this.currentLang.set(lang);
    try {
      localStorage.setItem('lang', lang);
    } catch {
      /* session-only */
    }
  }
}
