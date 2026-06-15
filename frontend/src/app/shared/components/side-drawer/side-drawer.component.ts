import {
  ChangeDetectionStrategy,
  Component,
  HostListener,
  input,
  output,
} from '@angular/core';
import { CommonModule } from '@angular/common';
import { TranslateModule } from '@ngx-translate/core';
import { MatIconModule } from '@angular/material/icon';
import { MatButtonModule } from '@angular/material/button';

/**
 * Right-side inspector drawer for row details (audit log payload, event
 * payload, camera quick view, etc.). Anchored fixed, escape closes.
 */
@Component({
  selector: 'app-side-drawer',
  standalone: true,
  imports: [CommonModule, TranslateModule, MatIconModule, MatButtonModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (open()) {
      <div
        class="fixed inset-0 z-[900]"
        style="background: var(--overlay-scrim);"
        (click)="closed.emit()"
        aria-hidden="true"
      ></div>
      <aside
        role="dialog"
        aria-modal="true"
        [attr.aria-label]="titleKey() ? (titleKey()! | translate) : title()"
        class="ivap-m3-native fixed top-0 right-0 bottom-0 z-[901] w-full sm:w-[480px] flex flex-col border-l ivap-panel"
        style="border-color: var(--mat-sys-outline-variant); box-shadow: var(--shadow-elevated); animation: slideInRight var(--duration-normal) var(--ease-snap);"
      >
        <header
          class="flex items-center justify-between gap-3 px-4 py-3 border-b"
          style="border-color: var(--border-color);"
        >
          <div class="flex items-center gap-2 min-w-0">
            @if (icon()) {
              <mat-icon style="color: var(--accent-cyan);">{{ icon() }}</mat-icon>
            }
            <h2 class="text-base font-semibold text-primary truncate">
              {{ titleKey() ? (titleKey()! | translate) : title() }}
            </h2>
          </div>
          <button
            mat-icon-button
            type="button"
            (click)="closed.emit()"
            [attr.aria-label]="'COMMON.CLOSE' | translate"
          >
            <mat-icon>close</mat-icon>
          </button>
        </header>
        <div class="flex-1 overflow-auto p-4">
          <ng-content></ng-content>
        </div>
        <ng-content select="[footer]"></ng-content>
      </aside>
    }
  `,
})
export class SideDrawerComponent {
  readonly open = input(false);
  readonly titleKey = input<string | undefined>();
  readonly title = input('');
  readonly icon = input('');

  readonly closed = output<void>();

  @HostListener('document:keydown.escape')
  onEscape(): void {
    if (this.open()) this.closed.emit();
  }
}
