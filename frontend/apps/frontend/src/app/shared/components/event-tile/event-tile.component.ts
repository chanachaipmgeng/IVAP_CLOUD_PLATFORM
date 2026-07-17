import { Component, EventEmitter, inject, Input, Output } from '@angular/core';
import { CommonModule, DecimalPipe } from '@angular/common';
import { MatIconModule } from '@angular/material/icon';
import { MatTooltipModule } from '@angular/material/tooltip';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { EventResponse } from '../../../core/models';
import { AppBadgeComponent, BadgeStatus } from '../app-badge/app-badge.component';
import {
  eventCameraLabel,
  eventConfidenceColor,
  eventConfidencePercent,
  eventDetectionCount,
  eventListPrimaryLabel,
  eventPipelineLabel,
  eventRelativeTime,
} from '../../../core/utils/event-display';
import { hasUnknownFaceDetection } from '../../../core/utils/face-matches-summary';
import {
  translateEventStatus,
  translateEventType,
} from '../../../core/utils/event-type-label';
import { environment } from '../../../../environments/environment';

@Component({
  selector: 'app-event-tile',
  standalone: true,
  imports: [
    CommonModule,
    MatIconModule,
    MatTooltipModule,
    TranslateModule,
    AppBadgeComponent,
    DecimalPipe,
  ],
  templateUrl: './event-tile.component.html',
  styleUrl: './event-tile.component.scss',
})
export class EventTileComponent {
  private translate = inject(TranslateService);

  @Input({ required: true }) event!: EventResponse;
  @Input() layout: 'horizontal' | 'gallery' = 'horizontal';
  
  @Output() cardClick = new EventEmitter<void>();
  @Output() previewEnter = new EventEmitter<MouseEvent>();
  @Output() previewLeave = new EventEmitter<void>();
  @Output() cardKeydown = new EventEmitter<KeyboardEvent>();

  get primaryLabel(): string {
    return eventListPrimaryLabel(this.event);
  }

  get eventTypeLabel(): string {
    return translateEventType(this.translate, this.event.event_type);
  }

  get statusBadge(): BadgeStatus {
    const st = this.event.status?.toLowerCase();
    switch (st) {
      case 'pending':
        return 'warning';
      case 'handled':
        return 'success';
      case 'dismissed':
        return 'offline';
      default:
        return 'info';
    }
  }

  get statusLabel(): string {
    return translateEventStatus(this.translate, this.event.status);
  }

  get pipelineLabel(): string {
    return eventPipelineLabel(this.event);
  }

  get cameraLabel(): string | null {
    return eventCameraLabel(this.event);
  }

  get confidencePercent(): number | null {
    return eventConfidencePercent(this.event.confidence);
  }

  get confidenceColor(): string {
    return eventConfidenceColor(this.event.confidence);
  }

  get relativeTime(): string {
    return eventRelativeTime(this.translate, this.event.created_at);
  }

  get detectionCount(): number {
    return eventDetectionCount(this.event);
  }

  get showUnknownFace(): boolean {
    return this.event.event_type === 'face_recognition' && hasUnknownFaceDetection(this.event.payload);
  }

  get hasClip(): boolean {
    return !!this.event.clip_url?.trim();
  }

  get listImageUrl(): string | null {
    const url = this.event.snapshot_thumbnail_url ?? this.event.snapshot_url;
    if (!url) return null;
    if (url.startsWith('http')) return url;
    return `${environment.staticUrl}${url.startsWith('/') ? url : `/${url}`}`;
  }

  onCardClick(): void {
    this.cardClick.emit();
  }

  onCardKeydown(ev: KeyboardEvent): void {
    this.cardKeydown.emit(ev);
    if (ev.key === 'Enter' || ev.key === ' ') {
      ev.preventDefault();
      this.cardClick.emit();
    }
  }

  onPreviewEnter(ev: MouseEvent): void {
    this.previewEnter.emit(ev);
  }

  onPreviewLeave(): void {
    this.previewLeave.emit();
  }
}
