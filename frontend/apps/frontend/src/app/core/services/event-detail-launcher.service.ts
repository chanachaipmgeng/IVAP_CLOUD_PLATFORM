import { Injectable, inject } from '@angular/core';
import { MatDialog } from '@angular/material/dialog';
import { ToastrService } from 'ngx-toastr';
import { TranslateService } from '@ngx-translate/core';

import { EventDetailDialogComponent } from '@app/shared/components/event-detail/event-detail-dialog.component';
import {
  eventResponseFromAlarmRow,
  eventResponseFromLivePayload,
  isPersistedEventId,
} from '@app/shared/components/event-detail/event-detail-from-live';
import { APP_M3_DIALOG_DEFAULTS } from '../dialog/app-dialog-defaults';
import { EventResponse } from '../models';
import { AlarmRowItem } from '../stores/alarm.store';
import { EventService } from './event.service';
import { TokenService } from './token.service';

/** Opens `EventDetailDialog` from notifications, toasts, or in-memory alarm rows. */
@Injectable({ providedIn: 'root' })
export class EventDetailLauncherService {
  private dialog = inject(MatDialog);
  private events = inject(EventService);
  private token = inject(TokenService);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);

  open(data: EventResponse): void {
    this.dialog.open(EventDetailDialogComponent, {
      ...APP_M3_DIALOG_DEFAULTS,
      data,
    });
  }

  openFromAlarmRow(row: AlarmRowItem): void {
    const companyId = row.company_id?.trim() || this.token.getCompanyId() || '';
    if (!companyId) {
      this.toastr.warning(this.translate.instant('VIDEO_WALL.DETAIL_NO_COMPANY'));
      return;
    }
    const fallback = eventResponseFromAlarmRow(row, companyId);
    if (isPersistedEventId(row.id)) {
      this.events.getById(String(row.id), companyId).subscribe({
        next: (e) => this.open(e),
        error: () => this.open(fallback),
      });
      return;
    }
    this.open(fallback);
  }

  /** WebSocket / toast payload (may include DB `id` after persist). */
  openFromWsPayload(event: Record<string, unknown>): void {
    const companyId =
      String(event['company_id'] ?? '').trim() || this.token.getCompanyId() || '';
    if (!companyId) {
      this.toastr.warning(this.translate.instant('VIDEO_WALL.DETAIL_NO_COMPANY'));
      return;
    }
    const at = event['timestamp']
      ? new Date(String(event['timestamp']))
      : new Date();
    const fallback = eventResponseFromLivePayload({
      pipeline_id: String(event['pipeline_id'] ?? ''),
      event_type: String(event['event_type'] ?? 'detection'),
      confidence: (event['confidence'] as number | null) ?? null,
      snapshot_url: (event['snapshot_url'] as string | null) ?? null,
      clip_url: (event['clip_url'] as string | null) ?? null,
      payload: (event['payload'] as Record<string, unknown> | null) ?? null,
      camera_id: (event['camera_id'] as string | null) ?? null,
      company_id: companyId,
      at,
    });
    const rawId = event['id'];
    if (rawId != null && isPersistedEventId(String(rawId))) {
      this.events.getById(String(rawId), companyId).subscribe({
        next: (e) => this.open(e),
        error: () => this.open(fallback),
      });
      return;
    }
    this.open(fallback);
  }
}
