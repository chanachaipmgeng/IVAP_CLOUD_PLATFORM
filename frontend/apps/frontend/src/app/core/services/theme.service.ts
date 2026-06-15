import { Injectable, signal } from '@angular/core';

const STORAGE_KEY = 'ai_vision_theme';

export type AppTheme = 'dark' | 'light';

@Injectable({ providedIn: 'root' })
export class ThemeService {
  /** ธีมที่ใช้งาน — สอดคล้องกับ `document.documentElement.dataset.theme` */
  readonly theme = signal<AppTheme>('dark');

  initFromStorage(): void {
    const raw = localStorage.getItem(STORAGE_KEY) as AppTheme | null;
    const t = raw === 'light' ? 'light' : 'dark';
    this.apply(t, false);
  }

  toggle(): void {
    this.apply(this.theme() === 'dark' ? 'light' : 'dark', true);
  }

  setTheme(t: AppTheme): void {
    this.apply(t, true);
  }

  private apply(t: AppTheme, persist: boolean): void {
    this.theme.set(t);
    const root = document.documentElement;
    root.dataset['theme'] = t;
    root.classList.remove('ivap-theme-dark', 'ivap-theme-light');
    root.classList.add(t === 'light' ? 'ivap-theme-light' : 'ivap-theme-dark');
    root.style.colorScheme = t === 'light' ? 'light' : 'dark';
    if (persist) localStorage.setItem(STORAGE_KEY, t);
  }
}
