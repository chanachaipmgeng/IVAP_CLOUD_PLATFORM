import { Component, CUSTOM_ELEMENTS_SCHEMA, ViewChild, ElementRef, AfterViewInit, inject, Input, Output, EventEmitter, OnChanges, SimpleChanges } from '@angular/core';
import { Router } from '@angular/router';
import { TranslateService } from '@ngx-translate/core';
import 'ninja-keys';

@Component({
  selector: 'app-command-palette',
  standalone: true,
  schemas: [CUSTOM_ELEMENTS_SCHEMA],
  template: `
    <ninja-keys #ninja class="ivap-m3-ninja dark" hideBreadcrumbs></ninja-keys>
  `,
  styles: [`
    .ivap-m3-ninja {
      --ninja-width: 640px;
      --ninja-modal-background: var(--mat-sys-surface-container-high);
      --ninja-accent-color: var(--mat-sys-primary);
      --ninja-text-color: var(--mat-sys-on-surface);
      --ninja-secondary-text-color: var(--mat-sys-on-surface-variant);
      --ninja-selected-background: color-mix(in srgb, var(--mat-sys-primary) 12%, transparent);
      --ninja-selected-text-color: var(--mat-sys-on-surface);
      --ninja-icon-color: var(--mat-sys-on-surface-variant);
      --ninja-placeholder-color: var(--mat-sys-on-surface-variant);
      --ninja-actions-height: 300px;
      --ninja-group-text-color: var(--mat-sys-on-surface-variant);
      z-index: 9999;
    }
  `]
})
export class CommandPaletteComponent implements AfterViewInit, OnChanges {
  @Input() open = false;
  @Output() closed = new EventEmitter<void>();

  @ViewChild('ninja') ninja!: ElementRef;

  private router = inject(Router);
  private translate = inject(TranslateService);

  ngAfterViewInit() {
    if (this.ninja?.nativeElement) {
      this.ninja.nativeElement.data = this.getActions();
      
      // Listen to ninja-keys closed event to sync state
      this.ninja.nativeElement.addEventListener('closed', () => {
        this.closed.emit();
      });
    }
  }

  ngOnChanges(changes: SimpleChanges) {
    if (changes['open'] && this.ninja?.nativeElement) {
      if (this.open) {
        this.ninja.nativeElement.open();
      } else {
        this.ninja.nativeElement.close();
      }
    }
  }

  private getActions() {
    return [
      {
        id: 'Dashboard',
        title: 'Dashboard',
        hotkey: 'ctrl+d',
        icon: '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="lucide lucide-layout-dashboard"><rect width="7" height="9" x="3" y="3" rx="1"/><rect width="7" height="5" x="14" y="3" rx="1"/><rect width="7" height="9" x="14" y="12" rx="1"/><rect width="7" height="5" x="3" y="16" rx="1"/></svg>',
        section: 'Navigation',
        handler: () => {
          this.router.navigate(['/app/dashboard']);
        }
      },
      {
        id: 'CommandCenter',
        title: 'Command Center',
        hotkey: 'ctrl+l',
        icon: '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="lucide lucide-video"><path d="m16 13 5.223 3.482a.5.5 0 0 0 .777-.416V7.87a.5.5 0 0 0-.752-.432L16 10.5"/><rect x="2" y="6" width="14" height="12" rx="2"/></svg>',
        section: 'Navigation',
        handler: () => {
          this.router.navigate(['/app/command-center']);
        }
      },
      {
        id: 'Cameras',
        title: 'Manage Cameras',
        hotkey: 'ctrl+c',
        icon: '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="lucide lucide-camera"><path d="M14.5 4h-5L7 7H4a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V9a2 2 0 0 0-2-2h-3l-2.5-3z"/><circle cx="12" cy="13" r="3"/></svg>',
        section: 'Navigation',
        handler: () => {
          this.router.navigate(['/app/cameras']);
        }
      },
      {
        id: 'Settings',
        title: 'Platform Settings',
        icon: '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="lucide lucide-settings"><path d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z"/><circle cx="12" cy="12" r="3"/></svg>',
        section: 'System',
        handler: () => {
          this.router.navigate(['/app/settings']);
        }
      }
    ];
  }
}
