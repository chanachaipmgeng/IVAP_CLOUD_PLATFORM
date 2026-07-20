import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { MAT_DIALOG_DATA, MatDialogModule } from '@angular/material/dialog';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { EventResponse } from '@app/core/models';
import { EventService } from '@app/core/services/event.service';
import { TokenService } from '@app/core/services/token.service';
import { eventCameraLabel, eventListPrimaryLabel, eventPipelineLabel } from '@app/core/utils/event-display';
import { translateEventStatus, translateEventType } from '@app/core/utils/event-type-label';
import { isPersistedEventId } from '@app/shared/components/event-detail/event-detail-from-live';
import { EventDetailViewComponent } from '@app/shared/components/event-detail/event-detail-view.component';
import { AppBadgeComponent, BadgeStatus } from '@app/shared/components/app-badge/app-badge.component';

/** เปิดจาก `MatDialog` — ส่ง `EventResponse` เป็น `data` */
@Component({
  selector: 'app-event-detail-dialog',
  standalone: true,
  host: {
    class: 'ivap-m3-native block',
  },
  imports: [
    MatDialogModule,
    MatButtonModule,
    MatIconModule,
    MatProgressBarModule,
    TranslateModule,
    EventDetailViewComponent,
    AppBadgeComponent,
  ],
  template: `
    <div mat-dialog-title class="!pb-3 !m-0">
      <div class="flex flex-wrap items-start justify-between gap-3 gap-y-2">
        <div class="min-w-0 flex-1">
          <p class="text-[10px] font-semibold uppercase tracking-wider m-0 mb-1" style="color: var(--text-muted);">
            {{ 'EVENTS.DETAIL_TITLE' | translate }}
          </p>
          <h2 class="text-lg sm:text-xl font-semibold tracking-tight m-0 leading-snug" style="color: var(--text-primary);">
            {{ primaryLabel() }}
          </h2>
          <div class="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs" style="color: var(--text-secondary);">
            @if (cameraLabel()) {
              <span class="inline-flex items-center gap-1 min-w-0">
                <mat-icon class="!text-sm !w-4 !h-4 shrink-0" style="color: var(--accent-cyan);">videocam</mat-icon>
                <span class="truncate max-w-[14rem] sm:max-w-none">{{ cameraLabel() }}</span>
              </span>
            }
            @if (pipelineLabel()) {
              <span class="inline-flex items-center gap-1 min-w-0">
                <mat-icon class="!text-sm !w-4 !h-4 shrink-0" style="color: var(--accent-purple);">account_tree</mat-icon>
                <span class="truncate max-w-[16rem] sm:max-w-none">{{ pipelineLabel() }}</span>
              </span>
            }
          </div>
        </div>
        <div class="flex flex-shrink-0 flex-wrap items-center gap-2">
          <app-badge [status]="statusBadge()" [pulse]="event().status === 'pending'" [text]="statusLabel()" />
          <span
            class="inline-flex items-center rounded-lg px-2.5 py-1 text-[11px] font-medium max-w-[12rem] truncate"
            style="background: rgba(245, 158, 11, 0.12); color: var(--accent-orange); border: 1px solid rgba(245, 158, 11, 0.25);"
            [title]="eventTypeLabel()"
          >
            {{ eventTypeLabel() }}
          </span>
        </div>
      </div>
    </div>

    @if (loading()) {
      <mat-progress-bar mode="indeterminate" />
    }

    <mat-dialog-content class="!mt-0 !max-h-[min(88vh,920px)] !overflow-y-auto">
      <app-event-detail-view [event]="event()" />
    </mat-dialog-content>
    <mat-dialog-actions align="end">
      <button mat-stroked-button mat-dialog-close type="button" class="!rounded-xl !px-5">
        {{ 'EVENTS.DETAIL_CLOSE' | translate }}
      </button>
    </mat-dialog-actions>
  `,
})
export class EventDetailDialogComponent implements OnInit {
  private eventService = inject(EventService);
  private tokenService = inject(TokenService);
  private translate = inject(TranslateService);
  private initialData: EventResponse = inject(MAT_DIALOG_DATA);

  event = signal<EventResponse>(this.initialData);
  loading = signal(false);

  primaryLabel = computed(() => eventListPrimaryLabel(this.event()));
  pipelineLabel = computed(() => eventPipelineLabel(this.event()));
  cameraLabel = computed(() => eventCameraLabel(this.event()));
  eventTypeLabel = computed(() => translateEventType(this.translate, this.event().event_type));
  statusLabel = computed(() => translateEventStatus(this.translate, this.event().status));

  statusBadge = computed((): BadgeStatus => {
    switch (this.event().status) {
      case 'pending':
        return 'warning';
      case 'handled':
        return 'success';
      case 'dismissed':
        return 'offline';
      default:
        return 'info';
    }
  });

  ngOnInit(): void {
    const id = this.initialData.id;
    if (!isPersistedEventId(id)) return;

    this.loading.set(true);
    const companyId = this.tokenService.getCompanyId() ?? undefined;
    this.eventService.getById(id, companyId).subscribe({
      next: (full) => {
        this.event.set(full);
        this.loading.set(false);
      },
      error: () => this.loading.set(false),
    });
  }
}
