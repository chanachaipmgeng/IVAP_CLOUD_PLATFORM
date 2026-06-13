import { DatePipe, DecimalPipe, JsonPipe } from '@angular/common';
import { Component, computed, inject, input, OnInit, signal } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatDialog } from '@angular/material/dialog';
import { MatIconModule } from '@angular/material/icon';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { TranslateModule } from '@ngx-translate/core';
import { EventResponse, NotificationDeliveryResponse } from '../../core/models';
import { EventService } from '../../core/services/event.service';
import { MediaStreamKind } from '../../core/models/media-stream-kind';
import { TokenService } from '../../core/services/token.service';
import { resolveApiMediaUrl } from '../../core/utils/api-media-url';
import { faceMatchesSummary, hasUnknownFaceDetection } from '../../core/utils/face-matches-summary';
import { MediaPlayerComponent } from '../../shared/components/media-player/media-player.component';
import { APP_M3_DIALOG_DEFAULTS } from '../../core/dialog/app-dialog-defaults';
import { EventFaceAssignDialogComponent } from './event-face-assign-dialog.component';
import {
  SaveToDatasetDialogComponent,
  SaveToDatasetDialogData,
} from '../../shared/components/save-to-dataset-dialog/save-to-dataset-dialog.component';

/**
 * เนื้อหารายละเอียดอีเวนต์ (snapshot, clip, metadata, payload) — ใช้ซ้ำใน dialog หรือหน้าอื่น
 */
@Component({
  selector: 'app-event-detail-view',
  standalone: true,
  host: { class: 'ivap-m3-native block' },
  imports: [DatePipe, DecimalPipe, JsonPipe, MatIconModule, MatButtonModule, MatProgressBarModule, TranslateModule, MediaPlayerComponent],
  template: `
    <div class="grid grid-cols-1 gap-6 lg:grid-cols-12 lg:gap-8 lg:items-start">
      <!-- Media column -->
      <div class="flex flex-col gap-6 lg:col-span-7 min-w-0">
        <section
          class="rounded-2xl overflow-hidden cyber-border shadow-lg"
          style="background: var(--section-panel-gradient); border-color: rgba(6, 182, 212, 0.15);"
        >
          <div
            class="flex items-center gap-2 px-4 py-2.5 border-b"
            style="border-color: var(--border-color); background: var(--section-header-bg);"
          >
            <mat-icon class="!text-lg" style="color: var(--accent-cyan);">photo_camera</mat-icon>
            <span class="text-xs font-semibold uppercase tracking-wider" style="color: var(--text-secondary);">
              {{ 'EVENTS.DETAIL_SNAPSHOT' | translate }}
            </span>
          </div>
          <div class="p-2 sm:p-3">
            @if (snapshotResolved()) {
              <app-media-player
                variant="chrome_only"
                [kinds]="snapshotStreamKinds"
                [shellClass]="eventMediaPlayerShell"
                [hostBg]="'var(--media-viewport-bg)'"
                [minHeight]="'200px'"
              >
                <div
                  media-player-body
                  class="flex flex-1 min-h-[200px] w-full justify-center items-center"
                  style="background: color-mix(in srgb, var(--media-viewport-bg) 65%, transparent);"
                >
                  <img
                    [src]="snapshotResolved()!"
                    [alt]="'EVENTS.DETAIL_SNAPSHOT' | translate"
                    class="w-full max-h-[min(52vh,520px)] object-contain"
                    (error)="onSnapshotImgError()"
                  />
                </div>
              </app-media-player>
            } @else {
              <div
                class="rounded-xl min-h-[200px] flex flex-col items-center justify-center gap-2 cyber-border"
                style="background: var(--bg-input); border-color: var(--border-color);"
              >
                <span class="icon-tile icon-tile--2xl" style="color: var(--text-muted);"><mat-icon>image_not_supported</mat-icon></span>
                <span class="text-sm" style="color: var(--text-muted);">{{ 'EVENTS.DETAIL_NO_SNAPSHOT' | translate }}</span>
              </div>
            }
            @if (canSaveSnapshot()) {
              <div class="flex justify-end px-2 pt-1">
                <button
                  mat-stroked-button
                  class="!rounded-lg !text-xs"
                  (click)="saveSnapshotToDataset()"
                >
                  <mat-icon class="!text-base">save_alt</mat-icon>
                  {{ 'SAVE_TO_DATASET.CTA' | translate }}
                </button>
              </div>
            }
          </div>
        </section>

        <section
          class="rounded-2xl overflow-hidden cyber-border shadow-lg"
          style="background: var(--section-panel-gradient); border-color: rgba(139, 92, 246, 0.12);"
        >
          <div
            class="flex items-center gap-2 px-4 py-2.5 border-b"
            style="border-color: var(--border-color); background: var(--section-header-bg);"
          >
            <mat-icon class="!text-lg" style="color: var(--accent-purple);">movie</mat-icon>
            <span class="text-xs font-semibold uppercase tracking-wider" style="color: var(--text-secondary);">
              {{ 'EVENTS.DETAIL_CLIP' | translate }}
            </span>
          </div>
          <div class="p-2 sm:p-3">
            @if (clipResolved()) {
              <app-media-player
                variant="html5"
                [kinds]="clipStreamKinds"
                [showKindBadge]="false"
                [shellClass]="eventClipPlayerShell"
                [hostBg]="'var(--media-viewport-bg)'"
                [minHeight]="eventClipMinHeight"
                [html5Src]="clipResolved()!"
                [html5Controls]="true"
                [html5Preload]="'metadata'"
                [html5HostClass]="'relative w-full h-full min-h-[min(36vh,360px)] flex items-center justify-center'"
                [html5HostBg]="'var(--media-viewport-bg)'"
                [html5VideoClass]="'w-full h-full min-h-[min(32vh,320px)] max-h-[min(48vh,480px)] object-contain bg-stream-stage'"
              />
            } @else {
              <div
                class="rounded-xl min-h-[160px] flex flex-col items-center justify-center gap-2 cyber-border"
                style="background: var(--bg-input); border-color: var(--border-color);"
              >
                <span class="icon-tile icon-tile--2xl" style="color: var(--text-muted);"><mat-icon>movie_off</mat-icon></span>
                <span class="text-sm" style="color: var(--text-muted);">{{ 'EVENTS.DETAIL_NO_CLIP' | translate }}</span>
              </div>
            }
          </div>
        </section>
      </div>

      <!-- Meta & payload column -->
      <div class="flex flex-col gap-4 lg:col-span-5 min-w-0 min-h-0">
        @if (faceSummaryLine() !== '—') {
          <div
            class="rounded-2xl px-4 py-3.5 border shadow-md"
            style="background: rgba(139, 92, 246, 0.1); border-color: rgba(139, 92, 246, 0.28);"
          >
            <div class="flex items-center gap-2 mb-2">
              <mat-icon class="!text-lg" style="color: var(--accent-purple);">face</mat-icon>
              <p class="text-[10px] uppercase font-semibold tracking-wider m-0" style="color: var(--text-muted);">
                {{ 'EVENTS.DETAIL_FACE_MATCHES' | translate }}
              </p>
            </div>
            <p class="text-sm font-medium leading-relaxed m-0" style="color: var(--text-primary);">{{ faceSummaryLine() }}</p>
          </div>
        }

        @if (showFaceAssignEntry()) {
          <button
            mat-flat-button
            type="button"
            class="w-full !rounded-xl !py-2.5 !text-sm font-semibold"
            style="background: linear-gradient(135deg, rgba(16, 185, 129, 0.25), rgba(6, 182, 212, 0.2)); color: var(--accent-green); border: 1px solid rgba(34, 197, 94, 0.35);"
            (click)="openFaceAssignDialog()"
          >
            <mat-icon class="align-middle mr-2 !text-xl">person_add</mat-icon>
            {{ 'EVENTS.FACE_ASSIGN_OPEN_BUTTON' | translate }}
          </button>
        }

        <div
          class="rounded-2xl p-4 border shadow-md"
          style="background: var(--section-panel-bg); border-color: var(--border-color);"
        >
          <div class="grid grid-cols-2 gap-3">
            <div class="rounded-xl p-3.5 border" style="background: var(--bg-input); border-color: var(--border-color);">
              <p class="text-[10px] uppercase font-semibold m-0" style="color: var(--text-muted);">
                {{ 'EVENTS.TYPE' | translate }}
              </p>
              <p class="text-sm font-semibold mt-1.5 m-0 break-words" style="color: var(--accent-orange);">
                {{ event().event_type }}
              </p>
            </div>
            <div class="rounded-xl p-3.5 border" style="background: var(--bg-input); border-color: var(--border-color);">
              <p class="text-[10px] uppercase font-semibold m-0" style="color: var(--text-muted);">
                {{ 'EVENTS.CONFIDENCE' | translate }}
              </p>
              <p class="text-sm font-semibold mt-1.5 m-0" style="color: var(--accent-green);">
                {{ event().confidence != null ? (event().confidence! * 100).toFixed(1) + '%' : '—' }}
              </p>
            </div>
            <div class="rounded-xl p-3.5 border col-span-2" style="background: var(--bg-input); border-color: var(--border-color);">
              <p class="text-[10px] uppercase font-semibold m-0" style="color: var(--text-muted);">
                {{ 'EVENTS.PIPELINE' | translate }}
              </p>
              <p class="text-xs font-mono mt-1.5 m-0 break-all leading-snug" style="color: var(--accent-cyan);">
                {{ event().pipeline_id }}
              </p>
            </div>
            <div class="rounded-xl p-3.5 border col-span-2" style="background: var(--bg-input); border-color: var(--border-color);">
              <p class="text-[10px] uppercase font-semibold m-0" style="color: var(--text-muted);">
                {{ 'EVENTS.DETAIL_STATUS' | translate }}
              </p>
              <p class="text-sm font-semibold mt-1.5 m-0" style="color: var(--text-secondary);">{{ event().status }}</p>
            </div>
            @if (event().camera_id) {
              <div class="rounded-xl p-3.5 border col-span-2" style="background: var(--bg-input); border-color: var(--border-color);">
                <p class="text-[10px] uppercase font-semibold m-0" style="color: var(--text-muted);">
                  {{ 'EVENTS.DETAIL_CAMERA' | translate }}
                </p>
                <p class="text-xs font-mono mt-1.5 m-0 break-all leading-snug" style="color: var(--accent-cyan);">
                  {{ event().camera_id }}
                </p>
              </div>
            }
            <div class="rounded-xl p-3.5 border col-span-2" style="background: var(--bg-input); border-color: var(--border-color);">
              <p class="text-[10px] uppercase font-semibold m-0" style="color: var(--text-muted);">
                {{ 'EVENTS.TIME' | translate }}
              </p>
              <p class="text-sm mt-1.5 m-0" style="color: var(--text-secondary);">{{ event().created_at | date: 'medium' }}</p>
            </div>
            @if (event().handled_at) {
              <div class="rounded-xl p-3.5 border col-span-2" style="background: var(--bg-input); border-color: var(--border-color);">
                <p class="text-[10px] uppercase font-semibold m-0" style="color: var(--text-muted);">
                  {{ 'EVENTS.DETAIL_HANDLED' | translate }}
                </p>
                <p class="text-sm mt-1.5 m-0" style="color: var(--text-secondary);">
                  {{ event().handled_at | date: 'medium' }}
                  @if (event().handled_by) {
                    <span class="text-xs font-mono ml-2" style="color: var(--text-muted);">· {{ event().handled_by }}</span>
                  }
                </p>
              </div>
            }
            @if (event().severity) {
              <div class="rounded-xl p-3.5 border" style="background: var(--bg-input); border-color: var(--border-color);">
                <p class="text-[10px] uppercase font-semibold m-0" style="color: var(--text-muted);">{{ 'EVENTS.SEVERITY' | translate }}</p>
                <p class="text-sm font-semibold mt-1.5 m-0 uppercase" style="color: var(--accent-orange);">{{ event().severity }}</p>
              </div>
            }
            @if (event().dedup_key) {
              <div class="rounded-xl p-3.5 border" style="background: var(--bg-input); border-color: var(--border-color);">
                <p class="text-[10px] uppercase font-semibold m-0" style="color: var(--text-muted);">{{ 'EVENTS.DEDUP_KEY' | translate }}</p>
                <p class="text-xs font-mono mt-1.5 m-0 break-all" style="color: var(--text-secondary);">{{ event().dedup_key }}</p>
              </div>
            }
            @if (event().sla_due_at) {
              <div class="rounded-xl p-3.5 border col-span-2" style="background: var(--bg-input); border-color: var(--border-color);">
                <p class="text-[10px] uppercase font-semibold m-0" style="color: var(--text-muted);">{{ 'EVENTS.SLA_DUE' | translate }}</p>
                <p class="text-sm mt-1.5 m-0" style="color: var(--text-secondary);">{{ event().sla_due_at | date: 'medium' }}</p>
              </div>
            }
          </div>
        </div>

        @if (deliveriesLoading() || deliveries().length) {
          <div class="rounded-2xl border overflow-hidden shadow-md" style="background: var(--section-panel-bg); border-color: var(--border-color);">
            <div class="flex items-center gap-2 px-4 py-2.5 border-b" style="border-color: var(--border-color); background: var(--section-header-bg);">
              <mat-icon class="!text-lg" style="color: var(--accent-cyan);">notifications_active</mat-icon>
              <span class="text-[10px] uppercase font-semibold tracking-wider" style="color: var(--text-muted);">
                {{ 'EVENTS.NOTIFICATION_DELIVERIES' | translate }}
              </span>
            </div>
            @if (deliveriesLoading()) {
              <mat-progress-bar mode="indeterminate" />
            } @else {
              <ul class="m-0 p-0 list-none divide-y" style="border-color: var(--border-color);">
                @for (d of deliveries(); track d.id) {
                  <li class="px-4 py-2.5 text-xs flex flex-wrap items-center justify-between gap-2">
                    <span class="font-mono uppercase" style="color: var(--accent-cyan);">{{ d.channel }}</span>
                    <span [style.color]="d.status === 'success' ? 'var(--accent-green)' : d.status === 'failed' ? 'var(--accent-red)' : 'var(--text-muted)'">
                      {{ d.status }}
                      @if (d.latency_ms != null) {
                        <span class="ml-1" style="color: var(--text-muted);">({{ d.latency_ms | number:'1.0-0' }} ms)</span>
                      }
                    </span>
                  </li>
                }
              </ul>
            }
          </div>
        }

        @if (event().payload) {
          <div
            class="rounded-2xl border overflow-hidden flex flex-col flex-1 min-h-0 shadow-md"
            style="background: var(--section-panel-bg); border-color: var(--border-color); max-height: min(42vh, 420px);"
          >
            <div
              class="flex items-center gap-2 px-4 py-2.5 border-b flex-shrink-0"
              style="border-color: var(--border-color); background: var(--section-header-bg);"
            >
              <mat-icon class="!text-lg" style="color: var(--text-muted);">data_object</mat-icon>
              <span class="text-[10px] uppercase font-semibold tracking-wider" style="color: var(--text-muted);">
                {{ 'EVENTS.DETAIL_PAYLOAD' | translate }}
              </span>
            </div>
            <pre
              class="text-xs font-mono overflow-auto flex-1 m-0 p-3 leading-relaxed"
              style="color: var(--text-secondary); background: var(--code-block-bg);"
              >{{ event().payload | json }}</pre
            >
          </div>
        }
      </div>
    </div>
  `,
})
export class EventDetailViewComponent implements OnInit {
  readonly clipStreamKinds = [MediaStreamKind.Html5EventClip];
  readonly snapshotStreamKinds = [MediaStreamKind.EventSnapshot];
  /** MatDialog + chrome_only/html5 need flex shell + min-height or media collapses to 0px. */
  readonly eventMediaPlayerShell =
    'relative w-full overflow-hidden border flex flex-col min-h-0 cyber-border';
  readonly eventClipPlayerShell =
    'relative w-full overflow-hidden border flex flex-col min-h-0 cyber-border min-h-[min(36vh,360px)]';
  readonly eventClipMinHeight = 'min(36vh, 360px)';

  private dialog = inject(MatDialog);
  private tokenService = inject(TokenService);
  private eventService = inject(EventService);

  event = input.required<EventResponse>();
  deliveries = signal<NotificationDeliveryResponse[]>([]);
  deliveriesLoading = signal(false);

  private snapshotUseThumbnail = signal(false);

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
  faceSummaryLine = computed(() => faceMatchesSummary(this.event().payload));

  onSnapshotImgError(): void {
    const e = this.event();
    if (!e.snapshot_url?.trim() || this.snapshotUseThumbnail()) return;
    this.snapshotUseThumbnail.set(true);
  }

  ngOnInit(): void {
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
