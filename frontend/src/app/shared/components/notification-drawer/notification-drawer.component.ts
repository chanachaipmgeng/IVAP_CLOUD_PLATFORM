import {
  ChangeDetectionStrategy,
  Component,
  EventEmitter,
  HostListener,
  Input,
  Output,
  computed,
  inject,
  signal,
} from '@angular/core';
import { CommonModule, DatePipe } from '@angular/common';
import { Router } from '@angular/router';
import { TranslateModule } from '@ngx-translate/core';
import { MatIconModule } from '@angular/material/icon';
import { MatButtonModule } from '@angular/material/button';
import { MatChipsModule } from '@angular/material/chips';
import { AlarmRowItem, AlarmStore } from '../../../core/stores/alarm.store';
import { EventDetailLauncherService } from '../../../core/services/event-detail-launcher.service';
import { resolveApiMediaUrl } from '../../../core/utils/api-media-url';

/**
 * Right-side notification drawer powered by `AlarmStore.latest`.
 * Click a row to open the event detail dialog.
 */
@Component({
  selector: 'app-notification-drawer',
  standalone: true,
  imports: [
    CommonModule,
    DatePipe,
    TranslateModule,
    MatIconModule,
    MatButtonModule,
    MatChipsModule,
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (open) {
      <div
        class="fixed inset-0 z-[900]"
        style="background: var(--overlay-scrim);"
        (click)="close.emit()"
        aria-hidden="true"
      ></div>
      <aside
        role="dialog"
        aria-modal="true"
        [attr.aria-label]="'A11Y.NOTIFICATIONS_DRAWER' | translate"
        class="fixed top-0 right-0 bottom-0 z-[901] w-full sm:w-[440px] flex flex-col border-l"
        style="background: var(--bg-card); border-color: var(--border-color); box-shadow: var(--shadow-elevated);"
      >
        <header
          class="flex items-center justify-between gap-2 px-4 py-3 border-b"
          style="border-color: var(--border-color);"
        >
          <div class="flex items-center gap-2 min-w-0">
            <mat-icon style="color: var(--accent-cyan);" aria-hidden="true">notifications</mat-icon>
            <h2 class="text-base font-semibold text-primary truncate">
              {{ 'NOTIF.TITLE' | translate }}
            </h2>
            @if (alarmStore.pendingCount() > 0) {
              <span
                class="text-xs px-2 py-0.5 rounded-full font-mono"
                style="background: rgba(245, 158, 11, 0.15); color: var(--accent-orange); border: 1px solid rgba(245, 158, 11, 0.3);"
              >{{ alarmStore.pendingCount() }}</span>
            }
          </div>
          <button
            mat-icon-button
            type="button"
            (click)="close.emit()"
            [attr.aria-label]="'COMMON.CLOSE' | translate"
          >
            <mat-icon aria-hidden="true">close</mat-icon>
          </button>
        </header>

        <div class="flex items-center gap-1 px-3 py-2 border-b" style="border-color: var(--border-color);">
          <button
            type="button"
            class="text-xs px-2.5 py-1 rounded-full font-medium transition-colors"
            [style.background]="filter() === 'all' ? 'rgba(6, 182, 212, 0.15)' : 'transparent'"
            [style.color]="filter() === 'all' ? 'var(--accent-cyan)' : 'var(--text-muted)'"
            [style.border]="'1px solid ' + (filter() === 'all' ? 'rgba(6, 182, 212, 0.3)' : 'var(--border-color)')"
            (click)="filter.set('all')"
          >{{ 'NOTIF.FILTER_ALL' | translate }}</button>
          <button
            type="button"
            class="text-xs px-2.5 py-1 rounded-full font-medium transition-colors"
            [style.background]="filter() === 'pending' ? 'rgba(6, 182, 212, 0.15)' : 'transparent'"
            [style.color]="filter() === 'pending' ? 'var(--accent-cyan)' : 'var(--text-muted)'"
            [style.border]="'1px solid ' + (filter() === 'pending' ? 'rgba(6, 182, 212, 0.3)' : 'var(--border-color)')"
            (click)="filter.set('pending')"
          >{{ 'NOTIF.FILTER_PENDING' | translate }}</button>

          <button
            type="button"
            class="ml-auto text-xs underline text-muted hover:text-primary"
            (click)="markRead()"
          >{{ 'NOTIF.MARK_READ' | translate }}</button>
        </div>

        <div class="flex-1 overflow-auto layout-scrollbar">
          @if (visible().length === 0) {
            <div class="px-4 py-10 text-center text-sm text-muted">
              {{ 'NOTIF.EMPTY' | translate }}
            </div>
          } @else {
            <ul class="divide-y" style="border-color: var(--border-color);">
              @for (row of visible(); track row.id) {
                <li>
                  <button
                    type="button"
                    class="w-full px-3 py-3 flex items-start gap-3 text-left transition-colors cursor-pointer hover:bg-[var(--hover-row)]"
                    (click)="openRow(row)"
                  >
                    @if (snapshotUrl(row.snapshot_url); as thumb) {
                      <img
                        [src]="thumb"
                        alt=""
                        class="w-12 h-12 rounded-lg object-cover shrink-0 border"
                        style="border-color: rgba(148, 163, 184, 0.2);"
                        loading="lazy"
                      />
                    } @else {
                      <div
                        class="w-12 h-12 rounded-lg flex items-center justify-center shrink-0"
                        style="background: rgba(245, 158, 11, 0.12);"
                      >
                        <mat-icon
                          class="!text-xl"
                          style="color: var(--accent-orange);"
                          aria-hidden="true"
                        >warning_amber</mat-icon>
                      </div>
                    }
                    <div class="flex-1 min-w-0">
                      <p class="text-sm text-primary truncate font-medium">{{ row.event_type }}</p>
                      <p class="text-[11px] text-muted flex items-center gap-1.5 flex-wrap">
                        <span>{{ row.at | date:'short' }}</span>
                        @if (row.confidence != null) {
                          <span class="font-mono">· {{ (row.confidence * 100).toFixed(0) }}%</span>
                        }
                      </p>
                      <p class="text-[10px] mt-1 m-0" style="color: var(--accent-cyan);">
                        {{ 'NOTIF.TAP_FOR_DETAIL' | translate }}
                      </p>
                    </div>
                    <mat-icon class="shrink-0 !text-lg" style="color: var(--text-muted);">chevron_right</mat-icon>
                  </button>
                </li>
              }
            </ul>
          }
        </div>

        <footer
          class="px-4 py-2 border-t flex items-center justify-between"
          style="border-color: var(--border-color);"
        >
          <button
            type="button"
            class="text-xs underline text-muted hover:text-primary"
            (click)="clearAll()"
          >{{ 'NOTIF.CLEAR' | translate }}</button>
          <button
            type="button"
            class="text-xs font-medium text-cyan"
            (click)="goEvents()"
          >{{ 'NOTIF.OPEN_EVENTS' | translate }}</button>
        </footer>
      </aside>
    }
  `,
})
export class NotificationDrawerComponent {
  protected alarmStore = inject(AlarmStore);
  private router = inject(Router);
  private eventDetail = inject(EventDetailLauncherService);

  @Input() open = false;
  @Output() close = new EventEmitter<void>();

  protected filter = signal<'all' | 'pending'>('all');

  protected visible = computed(() => this.alarmStore.latest());

  snapshotUrl(url: string | null | undefined): string | null {
    return resolveApiMediaUrl(url);
  }

  openRow(row: AlarmRowItem): void {
    this.close.emit();
    this.eventDetail.openFromAlarmRow(row);
  }

  goEvents(): void {
    this.close.emit();
    void this.router.navigate(['/app/events']);
  }

  markRead(): void {
    this.alarmStore.resetPending();
  }

  clearAll(): void {
    this.alarmStore.clearLatest();
    this.alarmStore.resetPending();
  }

  @HostListener('document:keydown.escape')
  onEscape(): void {
    if (this.open) this.close.emit();
  }
}
