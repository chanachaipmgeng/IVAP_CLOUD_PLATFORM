import { Component, inject, input } from '@angular/core';
import { RouterLink } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { TranslateModule } from '@ngx-translate/core';
import { ThemeService } from '../../core/services/theme.service';
import { LanguageSwitcherComponent } from '../../shared/components/language-switcher/language-switcher.component';

@Component({
  selector: 'app-auth-toolbar',
  standalone: true,
  imports: [
    MatButtonModule,
    MatIconModule,
    TranslateModule,
    RouterLink,
    LanguageSwitcherComponent,
  ],
  templateUrl: './auth-toolbar.component.html',
  styleUrl: './auth-shell.scss',
})
export class AuthToolbarComponent {
  protected readonly theme = inject(ThemeService);

  /** When set, shows a back link to login (register / forgot-password). */
  showBackToLogin = input(false);

  /** When set, shows a back link to the landing page. */
  showBackToHome = input(false);
}
