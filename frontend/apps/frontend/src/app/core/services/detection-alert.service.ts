import { Injectable, computed, inject } from '@angular/core';
import { Title } from '@angular/platform-browser';
import { Router } from '@angular/router';
import { ToastrService } from 'ngx-toastr';
import { TranslateService } from '@ngx-translate/core';
import { LiveAnnouncer } from '@angular/cdk/a11y';
import { WebSocketService } from './websocket.service';
import { AlarmStore } from '../stores/alarm.store';
import { AlertSoundService } from './alert-sound.service';
import { EventDetailLauncherService } from './event-detail-launcher.service';
import {
  EVENT_DETECTION_TOAST_CONFIG,
  EVENT_DETECTION_TOAST_MEDIA_CLASS,
  eventDetectionToastDurations,
} from '../config/event-toast.config';
import {
  buildDetectionToastHtml,
  detectionToastHasMedia,
} from '../utils/event-toast-message';
import { translateEventType } from '../utils/event-type-label';
import { filter } from 'rxjs/operators';

@Injectable({ providedIn: 'root' })
export class DetectionAlertService {
  private wsService = inject(WebSocketService);
  private toastr = inject(ToastrService);
  private router = inject(Router);
  private translate = inject(TranslateService);
  private titleService = inject(Title);
  private liveAnnouncer = inject(LiveAnnouncer);
  private alarmStore = inject(AlarmStore);
  private alertSound = inject(AlertSoundService);
  private eventDetail = inject(EventDetailLauncherService);

  pendingAlarmCount = computed(() => this.alarmStore.pendingCount());
  private recentToastKeys: string[] = [];
  private recentToastMax = 10;

  private blinkingInterval: ReturnType<typeof setInterval> | undefined;
  private isTitleBlinking = false;
  private originalTitle = '';

  constructor() {
    this.originalTitle = this.titleService.getTitle();
  }

  init(): void {
    this.alarmStore.refreshPendingCount();
    this.alertSound.loadRegistry();
    this.alertSound.loadPipelineOverrides();

    this.wsService
      .connectEvents()
      .pipe(
        filter((event) => {
          const eventType = (event['event_type'] as string) || '';
          return !eventType.startsWith('PIPELINE_');
        }),
      )
      .subscribe((event) => {
        this.handleIncomingEvent(event);
      });
  }

  setMuted(muted: boolean): void {
    this.alertSound.setMuted(muted);
  }

  /** Floating detection toast (top-right). Used by layout WS handler and dashboard live row. */
  showDetectionToast(
    event: Record<string, unknown>,
    options?: { playSound?: boolean; announce?: boolean; blinkTitle?: boolean },
  ): void {
    const camName =
      (event['camera_name'] as string)?.trim() ||
      this.translate.instant('EVENTS.COL_CAMERA');
    const eventType = String(event['event_type'] ?? '').trim();
    const typeLabel = eventType ? translateEventType(this.translate, eventType) : '';
    const confidence = event['confidence'] as number | undefined;
    const confStr =
      confidence != null ? ` · ${(confidence * 100).toFixed(0)}%` : '';

    const title = this.translate.instant('EVENTS.NEW_DETECTION_TITLE');
    const cameraLine = this.translate.instant('EVENTS.NEW_DETECTION_BODY', { camera: camName });
    const typeLine = typeLabel ? `${typeLabel}${confStr}` : undefined;
    const hintLine = this.translate.instant('NOTIF.TAP_FOR_DETAIL');
    const snapshotUrl = (event['snapshot_url'] as string | null) ?? null;
    const snapshotThumbnailUrl =
      (event['snapshot_thumbnail_url'] as string | null) ?? null;

    const messageParts = {
      cameraLine,
      typeLine,
      hintLine,
      snapshotUrl,
      snapshotThumbnailUrl,
      snapshotAlt: this.translate.instant('DASHBOARD.SNAPSHOT_ALT'),
    };
    const hasMedia = detectionToastHasMedia(messageParts);

    const toastRef = this.toastr.warning(buildDetectionToastHtml(messageParts), title, {
      ...EVENT_DETECTION_TOAST_CONFIG,
      ...eventDetectionToastDurations(this.alertSound.resolveToastSeconds(eventType)),
      toastClass: hasMedia ? EVENT_DETECTION_TOAST_MEDIA_CLASS : EVENT_DETECTION_TOAST_CONFIG.toastClass,
    });
    toastRef.onTap.subscribe(() => {
      this.eventDetail.openFromWsPayload(event);
    });

    if (options?.playSound !== false) {
      this.alertSound.play(eventType, (event['pipeline_id'] as string | null) ?? null);
    }
    if (options?.announce !== false) {
      this.announceDetection(String(camName));
    }
    if (options?.blinkTitle !== false) {
      this.startTitleBlink();
    }
  }

  private handleIncomingEvent(event: Record<string, unknown>): void {
    const status = event['status'] as string;
    if (status && status !== 'pending') return;

    const eventType = (event['event_type'] as string) || '';
    const dedupeKey = `${event['pipeline_id'] ?? ''}|${event['timestamp'] ?? ''}|${eventType}`;
    if (this.recentToastKeys.includes(dedupeKey)) {
      return;
    }
    this.recentToastKeys.push(dedupeKey);
    if (this.recentToastKeys.length > this.recentToastMax) {
      this.recentToastKeys.shift();
    }

    this.alarmStore.incrementPending(1);
    try {
      const at = event['timestamp'] ? new Date(event['timestamp'] as string) : new Date();
      this.alarmStore.pushLive({
        id: (event['id'] as number | string | undefined) ?? Date.now(),
        pipeline_id: (event['pipeline_id'] as string | null) ?? null,
        event_type: eventType,
        confidence: (event['confidence'] as number | null) ?? null,
        at,
        snapshot_url: (event['snapshot_url'] as string | null) ?? null,
        clip_url: (event['clip_url'] as string | null) ?? null,
        payload: (event['payload'] as Record<string, unknown> | null) ?? null,
        camera_id: (event['camera_id'] as string | null) ?? null,
        company_id: (event['company_id'] as string | null) ?? null,
      });
    } catch {
      /* ignore live event mirror errors */
    }

    const url = this.router.url;
    if (
      url.includes('/app/command-center/wall') ||
      url.includes('/app/live/wall') ||
      url.includes('/app/video-wall') ||
      url.includes('/app/dashboard')
    ) {
      this.alertSound.play(eventType, (event['pipeline_id'] as string | null) ?? null);
      this.announceDetection(
        String(event['camera_name'] || this.translate.instant('EVENTS.COL_CAMERA')),
      );
      return;
    }

    this.showDetectionToast(event);
  }

  private announceDetection(camera: string): void {
    try {
      const msg = this.translate.instant('A11Y.NEW_DETECTION', { camera });
      this.liveAnnouncer.announce(msg, 'polite');
    } catch {
      /* announcer optional */
    }
  }

  private startTitleBlink(): void {
    if (this.isTitleBlinking) return;
    this.isTitleBlinking = true;
    let blinkState = false;
    this.blinkingInterval = setInterval(() => {
      this.titleService.setTitle(
        blinkState
          ? `⚠️ ${this.translate.instant('WARNING')} - ${this.originalTitle}`
          : this.originalTitle,
      );
      blinkState = !blinkState;
    }, 1000);

    setTimeout(() => {
      this.stopTitleBlink();
    }, 10000);

    window.addEventListener('mousemove', () => this.stopTitleBlink(), { once: true });
    window.addEventListener('keydown', () => this.stopTitleBlink(), { once: true });
  }

  private stopTitleBlink(): void {
    if (!this.isTitleBlinking) return;
    clearInterval(this.blinkingInterval);
    this.titleService.setTitle(this.originalTitle);
    this.isTitleBlinking = false;
  }
}
