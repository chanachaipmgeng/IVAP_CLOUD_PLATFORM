import { Component, inject, OnInit } from '@angular/core';
import { RouterOutlet } from '@angular/router';
import { TranslateService } from '@ngx-translate/core';
import { ThemeService } from './core/services/theme.service';

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [RouterOutlet],
  template: '<router-outlet />',
})
export class App implements OnInit {
  private translate = inject(TranslateService);
  private theme = inject(ThemeService);

  ngOnInit(): void {
    this.theme.initFromStorage();
    this.translate.addLangs(['en', 'th']);
    this.translate.setDefaultLang('th');

    const savedLang = localStorage.getItem('lang');
    this.translate.use(savedLang || 'th');
  }
}
