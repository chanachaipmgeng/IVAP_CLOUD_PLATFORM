import { Component, HostListener, OnInit, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { TranslateModule } from '@ngx-translate/core';
import { MatIconModule } from '@angular/material/icon';
import { animate, style, transition, trigger } from '@angular/animations';

@Component({
  selector: 'app-offline-banner',
  standalone: true,
  imports: [CommonModule, TranslateModule, MatIconModule],
  animations: [
    trigger('slideDown', [
      transition(':enter', [
        style({ transform: 'translateY(-100%)', opacity: 0 }),
        animate('300ms cubic-bezier(0.4, 0, 0.2, 1)', style({ transform: 'translateY(0)', opacity: 1 }))
      ]),
      transition(':leave', [
        animate('300ms cubic-bezier(0.4, 0, 0.2, 1)', style({ transform: 'translateY(-100%)', opacity: 0 }))
      ])
    ])
  ],
  template: `
    @if (!isOnline() && !showRestored()) {
    <div @slideDown class="fixed top-0 left-0 right-0 z-[9999] flex items-center justify-center bg-red-600/90 text-white px-4 py-2 shadow-lg backdrop-blur-sm border-b border-red-500">
      <mat-icon class="mr-2 text-sm">wifi_off</mat-icon>
      <span class="text-sm font-medium">{{ 'OFFLINE.BANNER_MSG' | translate }}</span>
    </div>
    }

    @if (showRestored()) {
    <div @slideDown class="fixed top-0 left-0 right-0 z-[9999] flex items-center justify-center bg-emerald-600/90 text-white px-4 py-2 shadow-lg backdrop-blur-sm border-b border-emerald-500">
      <mat-icon class="mr-2 text-sm">wifi</mat-icon>
      <span class="text-sm font-medium">{{ 'OFFLINE.BANNER_RESTORED' | translate }}</span>
    </div>
    }
  `
})
export class OfflineBannerComponent implements OnInit {
  isOnline = signal(true);
  showRestored = signal(false);
  private restoredTimeout: ReturnType<typeof setTimeout> | undefined;

  ngOnInit() {
    // Initial check
    this.isOnline.set(navigator.onLine);
  }

  @HostListener('window:offline')
  onOffline() {
    this.isOnline.set(false);
    this.showRestored.set(false);
    if (this.restoredTimeout) {
      clearTimeout(this.restoredTimeout);
    }
  }

  @HostListener('window:online')
  onOnline() {
    this.isOnline.set(true);
    this.showRestored.set(true);
    
    // Show restored banner for 3 seconds then hide
    this.restoredTimeout = setTimeout(() => {
      this.showRestored.set(false);
    }, 3000);
  }
}
