import { Component, inject, input, OnInit, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatMenuModule } from '@angular/material/menu';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { ThemeService } from '../../core/services/theme.service';

@Component({
  selector: 'app-auth-toolbar',
  standalone: true,
  imports: [MatButtonModule, MatIconModule, MatMenuModule, TranslateModule, RouterLink],
  templateUrl: './auth-toolbar.component.html',
  styleUrl: './auth-shell.scss',
})
export class AuthToolbarComponent implements OnInit {
  protected readonly theme = inject(ThemeService);
  private translate = inject(TranslateService);

  /** When set, shows a back link to login (register / forgot-password). */
  showBackToLogin = input(false);

  currentLang = signal<string>('th');

  ngOnInit(): void {
    this.currentLang.set(this.translate.currentLang || this.translate.getDefaultLang() || 'th');
  }

  setLang(lang: 'en' | 'th'): void {
    this.translate.use(lang);
    this.currentLang.set(lang);
    try {
      localStorage.setItem('lang', lang);
    } catch {
      /* session-only */
    }
  }
}
