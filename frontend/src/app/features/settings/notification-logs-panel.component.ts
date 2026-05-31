import { Component, inject, OnInit, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { MatTableModule } from '@angular/material/table';
import { MatIconModule } from '@angular/material/icon';
import { AppBadgeComponent } from '../../shared/components/app-badge/app-badge.component';
import { EnterpriseFeaturesService, NotificationDelivery } from '../../core/services/enterprise-features.service';

@Component({
  selector: 'app-notification-logs-panel',
  standalone: true,
  imports: [CommonModule, MatTableModule, MatIconModule, AppBadgeComponent],
  template: `
    <div class="space-y-6">
      <div>
        <h3 class="text-lg font-medium text-primary m-0">Delivery Logs</h3>
        <p class="text-sm text-secondary m-0">Recent delivery attempts for webhook and LINE notifications.</p>
      </div>

      <div class="rounded-xl overflow-hidden border border-border bg-card">
        <table mat-table [dataSource]="logs()" class="w-full">
          <ng-container matColumnDef="channel">
            <th mat-header-cell *matHeaderCellDef class="!text-xs uppercase">Channel</th>
            <td mat-cell *matCellDef="let l" class="font-medium">
              <div class="flex items-center gap-2">
                <mat-icon [class.text-green-500]="l.channel === 'LINE'" [class.text-purple-500]="l.channel === 'Webhook'" class="!text-sm">
                  {{ l.channel === 'LINE' ? 'chat' : 'webhook' }}
                </mat-icon>
                {{ l.channel }}
              </div>
            </td>
          </ng-container>
          <ng-container matColumnDef="status">
            <th mat-header-cell *matHeaderCellDef class="!text-xs uppercase">Status</th>
            <td mat-cell *matCellDef="let l">
              <app-badge [status]="l.status === 'sent' ? 'success' : 'error'">{{ l.status }}</app-badge>
            </td>
          </ng-container>
          <ng-container matColumnDef="error">
            <th mat-header-cell *matHeaderCellDef class="!text-xs uppercase">Details</th>
            <td mat-cell *matCellDef="let l" class="text-xs text-secondary truncate max-w-xs">{{ l.error_detail || 'Delivered' }}</td>
          </ng-container>
          <ng-container matColumnDef="timestamp">
            <th mat-header-cell *matHeaderCellDef class="!text-xs uppercase text-right">Timestamp</th>
            <td mat-cell *matCellDef="let l" class="text-xs text-right whitespace-nowrap">{{ l.created_at | date:'medium' }}</td>
          </ng-container>

          <tr mat-header-row *matHeaderRowDef="columns"></tr>
          <tr mat-row *matRowDef="let row; columns: columns" class="hover-row"></tr>
        </table>
      </div>
    </div>
  `
})
export class NotificationLogsPanelComponent implements OnInit {
  private enterpriseService = inject(EnterpriseFeaturesService);

  columns = ['channel', 'status', 'error', 'timestamp'];
  logs = signal<NotificationDelivery[]>([]);

  ngOnInit() {
    this.enterpriseService.getNotificationDeliveries(100).subscribe(res => {
      this.logs.set(res);
    });
  }
}
