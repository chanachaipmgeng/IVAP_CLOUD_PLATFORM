import { Injectable, inject, signal } from '@angular/core';
import { Title } from '@angular/platform-browser';
import { Router } from '@angular/router';
import { ToastrService } from 'ngx-toastr';
import { TranslateService } from '@ngx-translate/core';
import { WebSocketService } from './websocket.service';
import { EventService } from './event.service';
import { filter } from 'rxjs/operators';

@Injectable({ providedIn: 'root' })
export class DetectionAlertService {
  private wsService = inject(WebSocketService);
  private eventService = inject(EventService);
  private toastr = inject(ToastrService);
  private router = inject(Router);
  private translate = inject(TranslateService);
  private titleService = inject(Title);

  pendingAlarmCount = signal(0);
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
    // Initial fetch of pending alarms
    this.eventService.getPendingCount().subscribe({
      next: (res) => this.pendingAlarmCount.set(res.count),
      error: () => {}, // Handle silently
    });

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

    this.pendingAlarmCount.update((c) => c + 1);

    // Context aware toast logic
    if (this.router.url.includes('/app/video-wall') || this.router.url.includes('/app/dashboard')) {
      // Dashboards handle their own display to avoid spam, but we still play sound if enabled
      this.playAlertSound();
      return;
    }

    this.playAlertSound();
    
    // Fallback labels
    const camName = event['camera_name'] || this.translate.instant('EVENTS.COL_CAMERA');
    const titleStr = this.translate.instant('EVENTS.NEW_DETECTION_TITLE', { camera: camName });
    this.toastr.warning(titleStr, this.translate.instant('WARNING'), {
      timeOut: 5000,
      progressBar: true,
      positionClass: 'toast-top-right',
    });

    this.startTitleBlink();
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
