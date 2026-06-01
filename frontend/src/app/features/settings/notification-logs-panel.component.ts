import { Component, inject, OnInit, signal } from '@angular/core';
import { DatePipe } from '@angular/common';
import { MatTableModule } from '@angular/material/table';
import { MatIconModule } from '@angular/material/icon';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { ToastrService } from 'ngx-toastr';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { AppBadgeComponent } from '../../shared/components/app-badge/app-badge.component';
import { EnterpriseFeaturesService, NotificationDelivery } from '../../core/services/enterprise-features.service';

@Component({
  selector: 'app-notification-logs-panel',
  standalone: true,
  imports: [
    DatePipe,
    MatTableModule,
    MatIconModule,
    MatProgressBarModule,
    TranslateModule,
    AppBadgeComponent,
  ],
  template: `
    <div class="space-y-6">
      <div>
        <h3 class="text-lg font-medium text-primary m-0">{{ 'NOTIFICATION_LOGS.TITLE' | translate }}</h3>
        <p class="text-sm text-secondary m-0">{{ 'NOTIFICATION_LOGS.SUBTITLE' | translate }}</p>
      </div>

      <div class="rounded-xl overflow-hidden glass-panel-strong cyber-border-hover page-panel">
        @if (loadingInitial()) {
          <mat-progress-bar mode="indeterminate" />
        }
        <table mat-table [dataSource]="logs()" class="w-full">
          <ng-container matColumnDef="channel">
            <th mat-header-cell *matHeaderCellDef class="!text-xs uppercase">
              {{ 'NOTIFICATION_LOGS.COL_CHANNEL' | translate }}
            </th>
            <td mat-cell *matCellDef="let l" class="font-medium">
              <div class="flex items-center gap-2">
                <mat-icon [class]="channelIconClass(l.channel)" class="!text-sm">
                  {{ channelIcon(l.channel) }}
                </mat-icon>
                {{ channelLabel(l.channel) }}
              </div>
            </td>
          </ng-container>
          <ng-container matColumnDef="status">
            <th mat-header-cell *matHeaderCellDef class="!text-xs uppercase">
              {{ 'NOTIFICATION_LOGS.COL_STATUS' | translate }}
            </th>
            <td mat-cell *matCellDef="let l">
              <app-badge [status]="statusBadge(l.status)">{{ statusLabel(l.status) }}</app-badge>
            </td>
          </ng-container>
          <ng-container matColumnDef="error">
            <th mat-header-cell *matHeaderCellDef class="!text-xs uppercase">
              {{ 'NOTIFICATION_LOGS.COL_DETAILS' | translate }}
            </th>
            <td mat-cell *matCellDef="let l" class="text-xs text-secondary truncate max-w-xs">
              {{ detailText(l) }}
            </td>
          </ng-container>
          <ng-container matColumnDef="timestamp">
            <th mat-header-cell *matHeaderCellDef class="!text-xs uppercase text-right">
              {{ 'NOTIFICATION_LOGS.COL_TIMESTAMP' | translate }}
            </th>
            <td mat-cell *matCellDef="let l" class="text-xs text-right whitespace-nowrap">
              {{ l.created_at | date: 'medium' }}
            </td>
          </ng-container>

          <tr mat-header-row *matHeaderRowDef="columns"></tr>
          <tr mat-row *matRowDef="let row; columns: columns" class="hover-row"></tr>
        </table>
        @if (!loadingInitial() && !logs().length) {
          <p class="text-xs text-center py-6 text-muted">{{ 'NOTIFICATION_LOGS.EMPTY' | translate }}</p>
        }
      </div>
    </div>
  `,
})
export class NotificationLogsPanelComponent implements OnInit {
  private enterpriseService = inject(EnterpriseFeaturesService);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);

  columns = ['channel', 'status', 'error', 'timestamp'];
  logs = signal<NotificationDelivery[]>([]);
  loadingInitial = signal(true);

  ngOnInit(): void {
    this.loadLogs();
  }

  loadLogs(): void {
    this.loadingInitial.set(true);
    this.enterpriseService.getNotificationDeliveries(100).subscribe({
      next: (res) => {
        this.logs.set(res);
        this.loadingInitial.set(false);
      },
      error: () => {
        this.loadingInitial.set(false);
        this.toastr.error(this.translate.instant('TOAST.ERROR'));
      },
    });
  }

  channelLabel(channel: string): string {
    const key = `NOTIFICATION_LOGS.CHANNEL_${channel.toLowerCase()}`;
    const translated = this.translate.instant(key);
    return translated === key ? channel : translated;
  }

  channelIcon(channel: string): string {
    switch (channel.toLowerCase()) {
      case 'line':
        return 'chat';
      case 'webhook':
        return 'webhook';
      case 'email':
        return 'mail';
      case 'telegram':
        return 'send';
      case 'discord':
        return 'forum';
      default:
        return 'notifications';
    }
  }

  channelIconClass(channel: string): string {
    switch (channel.toLowerCase()) {
      case 'line':
        return 'text-green-500';
      case 'webhook':
        return 'text-purple-500';
      case 'email':
        return 'text-cyan-500';
      case 'telegram':
        return 'text-sky-500';
      case 'discord':
        return 'text-indigo-500';
      default:
        return 'text-secondary';
    }
  }

  statusLabel(status: string): string {
    const key = `NOTIFICATION_LOGS.STATUS_${status.toLowerCase()}`;
    const translated = this.translate.instant(key);
    return translated === key ? status : translated;
  }

  statusBadge(status: string): 'success' | 'error' | 'warning' | 'info' {
    switch (status.toLowerCase()) {
      case 'success':
        return 'success';
      case 'failed':
        return 'error';
      case 'skipped':
        return 'warning';
      default:
        return 'info';
    }
  }

  detailText(row: NotificationDelivery): string {
    if (row.error_detail?.trim()) {
      return row.error_detail;
    }
    const status = row.status.toLowerCase();
    if (status === 'success') {
      if (row.latency_ms != null) {
        return this.translate.instant('NOTIFICATION_LOGS.DELIVERED_LATENCY', {
          ms: Math.round(row.latency_ms),
        });
      }
      return this.translate.instant('NOTIFICATION_LOGS.DELIVERED');
    }
    if (status === 'skipped') {
      return this.translate.instant('NOTIFICATION_LOGS.SKIPPED');
    }
    return '—';
  }
}
