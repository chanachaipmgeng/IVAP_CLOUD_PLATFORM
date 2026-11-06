import {
  ChangeDetectionStrategy,
  Component,
  HostListener,
  input,
  output,
  computed,
  inject,
  signal,
} from '@angular/core';
import { CommonModule, DatePipe } from '@angular/common';
import { Router } from '@angular/router';
import { TranslateModule } from '@ngx-translate/core';
import { MatIconModule } from '@angular/material/icon';
import { MatButtonModule } from '@angular/material/button';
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
  ],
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
        [attr.aria-label]="'A11Y.NOTIFICATIONS_DRAWER' | translate"
        class="ivap-m3-native fixed top-0 right-0 bottom-0 z-[901] w-full sm:w-[440px] flex flex-col border-l glass-panel-strong animate-slide-in-right"
        style="border-color: var(--mat-sys-outline-variant); box-shadow: var(--shadow-elevated);"
      >
        <header
          class="flex items-center justify-between gap-2 px-4 py-3 border-b"
          style="border-color: var(--mat-sys-outline-variant);"
        >
          <div class="flex items-center gap-2 min-w-0">
            <mat-icon style="color: var(--mat-sys-primary);" aria-hidden="true">notifications</mat-icon>
            <h2 class="text-base font-semibold truncate m-0" style="color: var(--mat-sys-on-surface);">
              {{ 'NOTIF.TITLE' | translate }}
            </h2>
            @if (alarmStore.pendingCount() > 0) {
              <span
                class="text-xs px-2 py-0.5 rounded-full font-mono"
                style="background: color-mix(in srgb, var(--mat-sys-tertiary) 16%, transparent); color: var(--mat-sys-tertiary); border: 1px solid var(--mat-sys-outline-variant);"
              >{{ alarmStore.pendingCount() }}</span>
            }
          </div>
          <button
            mat-icon-button
            type="button"
            (click)="closed.emit()"
            [attr.aria-label]="'COMMON.CLOSE' | translate"
          >
            <mat-icon aria-hidden="true">close</mat-icon>
          </button>
        </header>

        <div class="flex items-center gap-1 px-3 py-2 border-b" style="border-color: var(--mat-sys-outline-variant);">
          <button
            type="button"
            mat-stroked-button
            class="!rounded-full !text-xs !min-h-8 !px-3"
            [style.background]="filter() === 'all' ? 'color-mix(in srgb, var(--mat-sys-primary) 12%, transparent)' : 'transparent'"
            [style.color]="filter() === 'all' ? 'var(--mat-sys-primary)' : 'var(--mat-sys-on-surface-variant)'"
            (click)="filter.set('all')"
          >{{ 'NOTIF.FILTER_ALL' | translate }}</button>
          <button
            type="button"
            mat-stroked-button
            class="!rounded-full !text-xs !min-h-8 !px-3"
            [style.background]="filter() === 'pending' ? 'color-mix(in srgb, var(--mat-sys-primary) 12%, transparent)' : 'transparent'"
            [style.color]="filter() === 'pending' ? 'var(--mat-sys-primary)' : 'var(--mat-sys-on-surface-variant)'"
            (click)="filter.set('pending')"
          >{{ 'NOTIF.FILTER_PENDING' | translate }}</button>

          <button
            mat-button
            type="button"
            class="ml-auto !text-xs !min-h-8"
            (click)="markRead()"
          >{{ 'NOTIF.MARK_READ' | translate }}</button>
        </div>

        <div class="flex-1 overflow-auto layout-scrollbar">
          @if (visible().length === 0) {
            <div class="px-4 py-10 text-center text-sm" style="color: var(--mat-sys-on-surface-variant);">
              {{ 'NOTIF.EMPTY' | translate }}
            </div>
          } @else {
            <ul class="divide-y m-0 p-0 list-none" style="border-color: var(--mat-sys-outline-variant);">
              @for (row of visible(); track row.id) {
                <li>
                  <button
                    type="button"
                    class="hover-row w-full px-3 py-3 flex items-start gap-3 text-left transition-colors cursor-pointer"
                    (click)="openRow(row)"
                  >
                    @if (snapshotUrl(row.snapshot_url); as thumb) {
                      <img
                        [src]="thumb"
                        alt=""
                        class="w-12 h-12 rounded-lg object-cover shrink-0 border"
                        style="border-color: var(--mat-sys-outline-variant);"
                        loading="lazy"
                      />
                    } @else {
                      <div
                        class="icon-tile icon-tile--lg w-12 h-12 rounded-lg shrink-0"
                        style="background: color-mix(in srgb, var(--mat-sys-tertiary) 12%, transparent);"
                      >
                        <mat-icon
                          style="color: var(--mat-sys-tertiary);"
                          aria-hidden="true"
                        >warning_amber</mat-icon>
                      </div>
                    }
                    <div class="flex-1 min-w-0">
                      <p class="text-sm truncate font-medium m-0" style="color: var(--mat-sys-on-surface);">{{ row.event_type }}</p>
                      <p class="text-[11px] flex items-center gap-1.5 flex-wrap m-0 mt-0.5" style="color: var(--mat-sys-on-surface-variant);">
                        <span>{{ row.at | date:'short' }}</span>
                        @if (row.confidence != null) {
                          <span class="font-mono">· {{ (row.confidence * 100).toFixed(0) }}%</span>
                        }
                      </p>
                      <p class="text-[10px] mt-1 m-0" style="color: var(--mat-sys-primary);">
                        {{ 'NOTIF.TAP_FOR_DETAIL' | translate }}
                      </p>
                    </div>
                    <mat-icon class="shrink-0 !text-lg" style="color: var(--mat-sys-on-surface-variant);">chevron_right</mat-icon>
                  </button>
                </li>
              }
            </ul>
          }
        </div>

        <footer
          class="px-4 py-2 border-t flex items-center justify-between gap-2"
          style="border-color: var(--mat-sys-outline-variant);"
        >
          <button mat-stroked-button type="button" class="!text-xs" (click)="clearAll()">
            {{ 'NOTIF.CLEAR' | translate }}
          </button>
          <button mat-flat-button color="primary" type="button" class="!text-xs !min-h-8" (click)="goEvents()">
            {{ 'NOTIF.OPEN_EVENTS' | translate }}
          </button>
        </footer>
      </aside>
    }
  `,
})
export class NotificationDrawerComponent {
  protected alarmStore = inject(AlarmStore);
  private router = inject(Router);
  private eventDetail = inject(EventDetailLauncherService);

  readonly open = input(false);
  readonly closed = output<void>();

  protected filter = signal<'all' | 'pending'>('all');

  protected visible = computed(() => this.alarmStore.latest());

  snapshotUrl(url: string | null | undefined): string | null {
    return resolveApiMediaUrl(url);
  }

  openRow(row: AlarmRowItem): void {
    this.closed.emit();
    this.eventDetail.openFromAlarmRow(row);
  }

  goEvents(): void {
    this.closed.emit();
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
    if (this.open()) this.closed.emit();
  }
}
