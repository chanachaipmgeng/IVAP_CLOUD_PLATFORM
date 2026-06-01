import { Injectable, computed, inject } from '@angular/core';
import { Title } from '@angular/platform-browser';
import { Router } from '@angular/router';
import { ToastrService } from 'ngx-toastr';
import { TranslateService } from '@ngx-translate/core';
import { LiveAnnouncer } from '@angular/cdk/a11y';
import { WebSocketService } from './websocket.service';
import { EventService } from './event.service';
import { AlarmStore } from '../stores/alarm.store';
import { EventDetailLauncherService } from './event-detail-launcher.service';
import { filter } from 'rxjs/operators';

@Injectable({ providedIn: 'root' })
export class DetectionAlertService {
  private wsService = inject(WebSocketService);
  private eventService = inject(EventService);
  private toastr = inject(ToastrService);
  private router = inject(Router);
  private translate = inject(TranslateService);
  private titleService = inject(Title);
  private liveAnnouncer = inject(LiveAnnouncer);
  /** Phase 7 plan: shared SignalStore — navbar badge / dashboard / video-wall read here. */
  private alarmStore = inject(AlarmStore);
  private eventDetail = inject(EventDetailLauncherService);

  /** Reactive computed proxy to AlarmStore.pendingCount — keeps API compat with templates. */
  pendingAlarmCount = computed(() => this.alarmStore.pendingCount());
  private alertSound: HTMLAudioElement | null = null;
  private recentToastKeys: string[] = [];
  private recentToastMax = 10;
  private isMuted = false;

  private blinkingInterval: any;
  private isTitleBlinking = false;
  private originalTitle = '';

  constructor() {
    this.originalTitle = this.titleService.getTitle();
    try {
      this.alertSound = new Audio('assets/sounds/alert.mp3');
      this.alertSound.volume = 0.5;
    } catch {
      // Audio not available
    }
  }

  init(): void {
    // Phase 7 plan: pendingCount เก็บใน AlarmStore — refresh ครั้งแรกผ่าน store
    this.alarmStore.refreshPendingCount();

    this.wsService.connectEvents().pipe(
      filter(event => {
        const eventType = (event['event_type'] as string) || '';
        return !eventType.startsWith('PIPELINE_');
      })
    ).subscribe((event) => {
      this.handleIncomingEvent(event);
    });
  }

  setMuted(muted: boolean): void {
    this.isMuted = muted;
  }

  private handleIncomingEvent(event: any): void {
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
    // also push live event into store for dashboards/video-wall to consume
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

    // Context aware toast logic
    const camName = event['camera_name'] || this.translate.instant('EVENTS.COL_CAMERA');

    if (
      this.router.url.includes('/app/live/wall') ||
      this.router.url.includes('/app/video-wall') ||
      this.router.url.includes('/app/dashboard')
    ) {
      // Dashboards handle their own display to avoid spam, but we still play sound + announce
      this.playAlertSound();
      this.announceDetection(String(camName));
      return;
    }

    this.playAlertSound();

    const titleStr = this.translate.instant('EVENTS.NEW_DETECTION_TITLE', { camera: camName });
    const message = `${titleStr}\n${this.translate.instant('NOTIF.TAP_FOR_DETAIL')}`;
    const toastRef = this.toastr.warning(message, this.translate.instant('WARNING'), {
      timeOut: 8000,
      progressBar: true,
      positionClass: 'toast-top-right',
      tapToDismiss: false,
      closeButton: true,
      enableHtml: false,
    });
    toastRef.onTap.subscribe(() => {
      this.eventDetail.openFromWsPayload(event as Record<string, unknown>);
    });

    this.announceDetection(String(camName));
    this.startTitleBlink();
  }

  /** Announce new detection to screen readers via CDK LiveAnnouncer. */
  private announceDetection(camera: string): void {
    try {
      const msg = this.translate.instant('A11Y.NEW_DETECTION', { camera });
      this.liveAnnouncer.announce(msg, 'polite');
    } catch {
      /* announcer optional */
    }
  }

  private playAlertSound(): void {
    if (this.alertSound && !this.isMuted) {
      this.alertSound.currentTime = 0;
      this.alertSound.play().catch(() => {});
    }
  }

  private startTitleBlink(): void {
    if (this.isTitleBlinking) return;
    this.isTitleBlinking = true;
    let blinkState = false;
    this.blinkingInterval = setInterval(() => {
      this.titleService.setTitle(blinkState ? `⚠️ ${this.translate.instant('WARNING')} - ${this.originalTitle}` : this.originalTitle);
      blinkState = !blinkState;
    }, 1000);

    // Stop blinking after 10 seconds or when user interacts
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
