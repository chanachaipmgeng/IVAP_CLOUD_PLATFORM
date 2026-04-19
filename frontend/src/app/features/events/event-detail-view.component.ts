import { DatePipe, JsonPipe } from '@angular/common';
import { Component, computed, input } from '@angular/core';
import { MatIconModule } from '@angular/material/icon';
import { TranslateModule } from '@ngx-translate/core';
import { EventResponse } from '../../core/models';
import { MediaStreamKind } from '../../core/models/media-stream-kind';
import { resolveApiMediaUrl } from '../../core/utils/api-media-url';
import { faceMatchesSummary } from '../../core/utils/face-matches-summary';
import { MediaPlayerComponent } from '../../shared/components/media-player/media-player.component';

/**
 * เนื้อหารายละเอียดอีเวนต์ (snapshot, clip, metadata, payload) — ใช้ซ้ำใน dialog หรือหน้าอื่น
 */
@Component({
  selector: 'app-event-detail-view',
  standalone: true,
  imports: [DatePipe, JsonPipe, MatIconModule, TranslateModule, MediaPlayerComponent],
  template: `
    <div class="space-y-4">
      <div>
        <p class="text-xs font-semibold uppercase tracking-wider mb-2" style="color: var(--text-secondary);">
          {{ 'EVENTS.DETAIL_SNAPSHOT' | translate }}
        </p>
        @if (snapshotResolved()) {
          <app-media-player
            variant="chrome_only"
            [kinds]="snapshotStreamKinds"
            [shellClass]="'relative rounded-xl overflow-hidden cyber-border'"
            [hostBg]="'#000'"
          >
            <div media-player-body class="flex justify-center p-1">
              <img [src]="snapshotResolved()!" alt="" class="w-full object-contain max-h-80" />
            </div>
          </app-media-player>
        } @else {
          <div
            class="rounded-xl p-6 flex flex-col items-center gap-2 cyber-border"
            style="background: var(--bg-input); border-color: var(--border-color);"
          >
            <mat-icon style="color: var(--text-muted); font-size: 40px; width: 40px; height: 40px;"
              >image_not_supported</mat-icon
            >
            <span class="text-sm" style="color: var(--text-muted);">{{ 'EVENTS.DETAIL_NO_SNAPSHOT' | translate }}</span>
          </div>
        }
      </div>

      <div>
        <p class="text-xs font-semibold uppercase tracking-wider mb-2" style="color: var(--text-secondary);">
          {{ 'EVENTS.DETAIL_CLIP' | translate }}
        </p>
        @if (clipResolved()) {
          <app-media-player
            variant="html5"
            [kinds]="clipStreamKinds"
            [shellClass]="'relative'"
            [hostBg]="'transparent'"
            [html5Src]="clipResolved()!"
            [html5HostClass]="'rounded-xl overflow-hidden cyber-border'"
            [html5HostBg]="'#000'"
            [html5VideoClass]="'w-full max-h-72 object-contain bg-black'"
          />
        } @else {
          <div
            class="rounded-xl p-6 flex flex-col items-center gap-2 cyber-border"
            style="background: var(--bg-input); border-color: var(--border-color);"
          >
            <mat-icon style="color: var(--text-muted); font-size: 40px; width: 40px; height: 40px;"
              >movie_off</mat-icon
            >
            <span class="text-sm" style="color: var(--text-muted);">{{ 'EVENTS.DETAIL_NO_CLIP' | translate }}</span>
          </div>
        }
      </div>

      @if (faceSummaryLine() !== '—') {
        <div class="rounded-lg px-3 py-2.5" style="background: rgba(139, 92, 246, 0.08); border: 1px solid rgba(139, 92, 246, 0.2);">
          <p class="text-[10px] uppercase font-semibold tracking-wider mb-1" style="color: var(--text-muted);">
            {{ 'EVENTS.DETAIL_FACE_MATCHES' | translate }}
          </p>
          <p class="text-sm" style="color: var(--text-primary);">{{ faceSummaryLine() }}</p>
        </div>
      }

      <div class="grid grid-cols-2 gap-3">
        <div class="rounded-lg p-3" style="background: var(--bg-input);">
          <p class="text-[10px] uppercase font-semibold" style="color: var(--text-muted);">
            {{ 'EVENTS.TYPE' | translate }}
          </p>
          <p class="text-sm font-medium mt-1" style="color: var(--accent-orange);">{{ event().event_type }}</p>
        </div>
        <div class="rounded-lg p-3" style="background: var(--bg-input);">
          <p class="text-[10px] uppercase font-semibold" style="color: var(--text-muted);">
            {{ 'EVENTS.CONFIDENCE' | translate }}
          </p>
          <p class="text-sm font-medium mt-1" style="color: var(--accent-green);">
            {{ event().confidence != null ? (event().confidence! * 100).toFixed(1) + '%' : '—' }}
          </p>
        </div>
        <div class="rounded-lg p-3" style="background: var(--bg-input);">
          <p class="text-[10px] uppercase font-semibold" style="color: var(--text-muted);">
            {{ 'EVENTS.PIPELINE' | translate }}
          </p>
          <p class="text-xs font-mono mt-1 break-all" style="color: var(--accent-cyan);">{{ event().pipeline_id }}</p>
        </div>
        <div class="rounded-lg p-3" style="background: var(--bg-input);">
          <p class="text-[10px] uppercase font-semibold" style="color: var(--text-muted);">
            {{ 'EVENTS.DETAIL_STATUS' | translate }}
          </p>
          <p class="text-sm font-medium mt-1" style="color: var(--text-secondary);">{{ event().status }}</p>
        </div>
        @if (event().camera_id) {
          <div class="rounded-lg p-3 col-span-2" style="background: var(--bg-input);">
            <p class="text-[10px] uppercase font-semibold" style="color: var(--text-muted);">
              {{ 'EVENTS.DETAIL_CAMERA' | translate }}
            </p>
            <p class="text-xs font-mono mt-1 break-all" style="color: var(--accent-cyan);">{{ event().camera_id }}</p>
          </div>
        }
        <div class="rounded-lg p-3 col-span-2" style="background: var(--bg-input);">
          <p class="text-[10px] uppercase font-semibold" style="color: var(--text-muted);">
            {{ 'EVENTS.TIME' | translate }}
          </p>
          <p class="text-sm mt-1" style="color: var(--text-secondary);">{{ event().created_at | date: 'medium' }}</p>
        </div>
        @if (event().handled_at) {
          <div class="rounded-lg p-3 col-span-2" style="background: var(--bg-input);">
            <p class="text-[10px] uppercase font-semibold" style="color: var(--text-muted);">
              {{ 'EVENTS.DETAIL_HANDLED' | translate }}
            </p>
            <p class="text-sm mt-1" style="color: var(--text-secondary);">
              {{ event().handled_at | date: 'medium' }}
              @if (event().handled_by) {
                <span class="text-xs font-mono ml-2" style="color: var(--text-muted);">· {{ event().handled_by }}</span>
              }
            </p>
          </div>
        }
      </div>

      @if (event().payload) {
        <div class="rounded-lg p-3" style="background: var(--bg-input);">
          <p class="text-[10px] uppercase font-semibold mb-2" style="color: var(--text-muted);">
            {{ 'EVENTS.DETAIL_PAYLOAD' | translate }}
          </p>
          <pre
            class="text-xs font-mono overflow-auto max-h-48 p-2 rounded"
            style="color: var(--text-secondary); background: rgba(0,0,0,0.25);"
            >{{ event().payload | json }}</pre
          >
        </div>
      }
    </div>
  `,
})
export class EventDetailViewComponent {
  readonly clipStreamKinds = [MediaStreamKind.Html5EventClip];
  readonly snapshotStreamKinds = [MediaStreamKind.EventSnapshot];

  event = input.required<EventResponse>();

  snapshotResolved = computed(() => resolveApiMediaUrl(this.event().snapshot_url));
  clipResolved = computed(() => resolveApiMediaUrl(this.event().clip_url));
  faceSummaryLine = computed(() => faceMatchesSummary(this.event().payload));
}
