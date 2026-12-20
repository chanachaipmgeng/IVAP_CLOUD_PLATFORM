import { DatePipe, DecimalPipe, JsonPipe } from '@angular/common';
import { Component, computed, effect, inject, input, OnInit, signal } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatDialog } from '@angular/material/dialog';
import { MatIconModule } from '@angular/material/icon';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { EventResponse, NotificationDeliveryResponse } from '@app/core/models';
import { EventService } from '@app/core/services/event.service';
import { MediaStreamKind } from '@app/core/models/media-stream-kind';
import { TokenService } from '@app/core/services/token.service';
import { resolveApiMediaUrl } from '@app/core/utils/api-media-url';
import { faceMatchesSummary, hasUnknownFaceDetection } from '@app/core/utils/face-matches-summary';
import {
  eventCameraLabel,
  eventDetectionLabels,
  eventListPrimaryLabel,
  eventListSecondaryHint,
  eventPipelineLabel,
  smokingIdentityNames,
} from '@app/core/utils/event-display';
import { translateEventStatus, translateEventType } from '@app/core/utils/event-type-label';
import { MediaPlayerComponent } from '@app/shared/components/media-player/media-player.component';
import { AppBadgeComponent, BadgeStatus } from '@app/shared/components/app-badge/app-badge.component';
import { ViewToggleComponent } from '@app/shared/components/view-toggle/view-toggle.component';
import type { ViewToggleOption } from '@app/shared/components/view-toggle/view-toggle.model';
import { APP_M3_DIALOG_DEFAULTS } from '@app/core/dialog/app-dialog-defaults';
import { EventFaceAssignDialogComponent } from '@app/shared/components/event-detail/event-face-assign-dialog.component';
import { isPersistedEventId } from '@app/shared/components/event-detail/event-detail-from-live';
import {
  SaveToDatasetDialogComponent,
  SaveToDatasetDialogData,
} from '@app/shared/components/save-to-dataset-dialog/save-to-dataset-dialog.component';

/**
 * เนื้อหารายละเอียดอีเวนต์ (snapshot, clip, metadata, payload) — ใช้ซ้ำใน dialog หรือหน้าอื่น
 */
@Component({
  selector: 'app-event-detail-view',
  standalone: true,
  host: { class: 'ivap-m3-native block' },
  imports: [
    DatePipe,
    DecimalPipe,
    JsonPipe,
    MatIconModule,
    MatButtonModule,
    MatProgressBarModule,
    TranslateModule,
    MediaPlayerComponent,
    AppBadgeComponent,
    ViewToggleComponent,
  ],
  templateUrl: './event-detail-view.component.html',
  styleUrl: './event-detail-view.component.scss',
})
export class EventDetailViewComponent implements OnInit {
  readonly clipStreamKinds = [MediaStreamKind.Html5EventClip];
  readonly snapshotStreamKinds = [MediaStreamKind.EventSnapshot];
  /** MatDialog + chrome_only/html5 need flex shell + min-height or media collapses to 0px. */
  readonly eventMediaPlayerShell =
    'relative w-full overflow-hidden border flex flex-col min-h-0';
  readonly eventClipPlayerShell =
    'relative w-full overflow-hidden border flex flex-col min-h-0 min-h-[min(36vh,360px)]';
  readonly eventClipMinHeight = 'min(36vh, 360px)';
  readonly mediaToggleOptions: readonly ViewToggleOption[] = [
    { value: 'snapshot', labelKey: 'EVENTS.DETAIL_TAB_SNAPSHOT', icon: 'photo_camera' },
    { value: 'clip', labelKey: 'EVENTS.DETAIL_TAB_CLIP', icon: 'movie' },
  ];

  private dialog = inject(MatDialog);
  private tokenService = inject(TokenService);
  private eventService = inject(EventService);
  private translate = inject(TranslateService);

  event = input.required<EventResponse>();
  deliveries = signal<NotificationDeliveryResponse[]>([]);
  deliveriesLoading = signal(false);
  mediaView = signal<'snapshot' | 'clip'>('snapshot');

  private snapshotUseThumbnail = signal(false);

  primaryLabel = computed(() => eventListPrimaryLabel(this.event()));
  secondaryHint = computed(() => eventListSecondaryHint(this.event()));
  pipelineLabel = computed(() => eventPipelineLabel(this.event()));
  cameraLabel = computed(() => eventCameraLabel(this.event()));
  detectionLabels = computed(() => eventDetectionLabels(this.event().payload));
  eventTypeLabel = computed(() => translateEventType(this.translate, this.event().event_type));
  statusLabel = computed(() => translateEventStatus(this.translate, this.event().status));
  handledByLabel = computed(() => {
    const name = this.event().handled_by_name?.trim();
    if (name) return name;
    return this.event().handled_by?.trim() || null;
  });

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

  confidenceBarColor = computed(() => {
    const c = this.event().confidence;
    if (c == null) return 'var(--text-muted)';
    if (c >= 0.8) return 'var(--accent-green)';
    if (c >= 0.5) return 'var(--accent-orange)';
    return 'var(--accent-red)';
  });

  snapshotResolved = computed(() => {
    const e = this.event();
    const primary = resolveApiMediaUrl(e.snapshot_url);
    if (primary && !this.snapshotUseThumbnail()) return primary;
    return (
      resolveApiMediaUrl(e.snapshot_thumbnail_url) ??
      primary
    );
  });
  clipResolved = computed(() => resolveApiMediaUrl(this.event().clip_url));
  hasSnapshot = computed(() => Boolean(this.snapshotResolved()));
  hasClip = computed(() => Boolean(this.clipResolved()));
  showMediaToggle = computed(() => this.hasSnapshot() && this.hasClip());
  faceSummaryLine = computed(() => faceMatchesSummary(this.event().payload));
  smokingIdentityLine = computed(() => smokingIdentityNames(this.event().payload));

  private lastSyncedEventId = '';

  private readonly syncDefaultMediaView = effect(() => {
    const id = this.event().id;
    if (id === this.lastSyncedEventId) return;
    this.lastSyncedEventId = id;
    if (this.hasSnapshot()) {
      this.mediaView.set('snapshot');
    } else if (this.hasClip()) {
      this.mediaView.set('clip');
    }
  });

  onMediaViewChange(view: string): void {
    if (view === 'snapshot' || view === 'clip') {
      this.mediaView.set(view);
    }
  }

  onSnapshotImgError(): void {
    const e = this.event();
    if (!e.snapshot_url?.trim() || this.snapshotUseThumbnail()) return;
    this.snapshotUseThumbnail.set(true);
  }

  ngOnInit(): void {
    if (!isPersistedEventId(this.event().id)) return;

    this.deliveriesLoading.set(true);
    const cid = this.tokenService.getCompanyId() ?? undefined;
    this.eventService.listNotificationDeliveries(this.event().id, cid).subscribe({
      next: (rows) => {
        this.deliveries.set(rows);
        this.deliveriesLoading.set(false);
      },
      error: () => this.deliveriesLoading.set(false),
    });
  }

  private canManageFaceEnrollment = computed(() => {
    const r = this.tokenService.getRole();
    return r === 'company_admin' || r === 'superadmin';
  });

  /** แสดงปุ่มเปิด dialog ลงทะเบียนใบหน้า (เงื่อนไขเดิมกับบล็อก inline เดิม) */
  showFaceAssignEntry = computed(() => {
    const e = this.event();
    if (e.event_type !== 'face_recognition') return false;
    if (!this.canManageFaceEnrollment()) return false;
    if (!this.snapshotResolved()) return false;
    return hasUnknownFaceDetection(e.payload);
  });

  openFaceAssignDialog(): void {
    this.dialog.open(EventFaceAssignDialogComponent, {
      ...APP_M3_DIALOG_DEFAULTS,
      data: { event: this.event() },
    });
  }

  /** Phase 2.6 — save the event snapshot into a dataset for retraining. */
  saveSnapshotToDataset(): void {
    const url = this.event().snapshot_url;
    if (!url) return;
    const data: SaveToDatasetDialogData = {
      sourcePath: url,
      defaultLabel: this.event().event_type,
      sourceKind: 'snapshot',
    };
    this.dialog.open(SaveToDatasetDialogComponent, { ...APP_M3_DIALOG_DEFAULTS, data });
  }

  /** Used by template to know whether to show the Save-to-dataset CTA. */
  canSaveSnapshot = computed(() => Boolean(this.event().snapshot_url) && this.canManageFaceEnrollment());
}
