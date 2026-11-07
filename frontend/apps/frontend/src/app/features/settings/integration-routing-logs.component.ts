import { Component, input, output } from '@angular/core';
import { DatePipe } from '@angular/common';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { MatSelectModule } from '@angular/material/select';
import { MatTableModule } from '@angular/material/table';
import { MatTooltipModule } from '@angular/material/tooltip';
import { TranslateModule } from '@ngx-translate/core';
import {
  IntegrationDeliveryResponse,
  IntegrationEndpointResponse,
} from '@app/core/models';
import { IvapFormFieldDirective } from '@app/shared/components/ivap-form-field/ivap-form-field.directive';
import { deliveryCanRetry } from './integration-routing-panel.helpers';

/** Presentational delivery-logs panel for integration routing. */
@Component({
  selector: 'app-integration-routing-logs',
  standalone: true,
  imports: [
    DatePipe,
    MatButtonModule,
    MatFormFieldModule,
    MatIconModule,
    MatProgressBarModule,
    MatSelectModule,
    MatTableModule,
    MatTooltipModule,
    TranslateModule,
    IvapFormFieldDirective,
  ],
  template: `
    <div class="space-y-3 ivap-panel ivap-panel-body">
      <div class="flex items-center justify-between gap-4 flex-wrap">
        <div>
          <h4 class="text-sm font-semibold text-primary m-0">{{ 'INTEGRATION.LOGS_TITLE' | translate }}</h4>
          <p class="text-xs text-secondary m-0">{{ 'INTEGRATION.LOGS_SUBTITLE' | translate }}</p>
        </div>
        <div class="flex items-center gap-2">
          <button
            mat-stroked-button
            type="button"
            (click)="retryFiltered.emit()"
            [disabled]="loadingLogs() || !hasRetryable()"
            [matTooltip]="hasRetryable() ? ('INTEGRATION.RETRY_FILTERED' | translate) : ('INTEGRATION.RETRY_FILTERED_DISABLED' | translate)"
          >
            <mat-icon>replay</mat-icon>
            {{ 'INTEGRATION.RETRY_FILTERED' | translate }}
          </button>
          <button mat-stroked-button type="button" (click)="refresh.emit()">
            <mat-icon>refresh</mat-icon>
            {{ 'COMMON.REFRESH' | translate }}
          </button>
        </div>
      </div>

      <div class="grid grid-cols-1 md:grid-cols-3 gap-3 ivap-filter-toolbar">
        <mat-form-field ivapField="toolbar" appearance="outline" subscriptSizing="dynamic" class="w-full">
          <mat-label>{{ 'INTEGRATION.LOGS_DESTINATION' | translate }}</mat-label>
          <mat-select [value]="selectedLogIntegrationId()" (valueChange)="logIntegrationChange.emit($event)">
            <mat-option value="">{{ 'INTEGRATION.ALL_DESTINATIONS' | translate }}</mat-option>
            @for (i of integrations(); track i.id) {
              <mat-option [value]="i.id">{{ i.name }}</mat-option>
            }
          </mat-select>
        </mat-form-field>
        <mat-form-field ivapField="toolbar" appearance="outline" subscriptSizing="dynamic" class="w-full">
          <mat-label>{{ 'INTEGRATION.LOGS_STATUS' | translate }}</mat-label>
          <mat-select [value]="selectedLogStatus()" (valueChange)="logStatusChange.emit($event)">
            <mat-option value="">{{ 'COMMON.ALL' | translate }}</mat-option>
            <mat-option value="pending">pending</mat-option>
            <mat-option value="success">success</mat-option>
            <mat-option value="failed">failed</mat-option>
            <mat-option value="dead_letter">dead_letter</mat-option>
          </mat-select>
        </mat-form-field>
      </div>

      <div class="text-xs" [class.text-amber-400]="retryableCount() > 0" [class.text-secondary]="retryableCount() === 0">
        {{ 'INTEGRATION.LOGS_RETRYABLE_SUMMARY' | translate: { retryable: retryableCount(), total: deliveries().length } }}
      </div>

      <div class="rounded-xl overflow-hidden ivap-panel">
        @if (loadingLogs()) {
          <mat-progress-bar mode="indeterminate" />
        }
        <table mat-table [dataSource]="deliveries()" class="w-full">
          <ng-container matColumnDef="endpoint">
            <th mat-header-cell *matHeaderCellDef>{{ 'INTEGRATION.COL_DESTINATION' | translate }}</th>
            <td mat-cell *matCellDef="let row" class="text-xs">{{ endpointName(row.integration_endpoint_id) }}</td>
          </ng-container>
          <ng-container matColumnDef="status">
            <th mat-header-cell *matHeaderCellDef>{{ 'COMMON.STATUS' | translate }}</th>
            <td mat-cell *matCellDef="let row" class="text-xs">{{ row.status }}</td>
          </ng-container>
          <ng-container matColumnDef="attempt">
            <th mat-header-cell *matHeaderCellDef>{{ 'INTEGRATION.COL_ATTEMPT' | translate }}</th>
            <td mat-cell *matCellDef="let row" class="text-xs">{{ row.attempt_count }}</td>
          </ng-container>
          <ng-container matColumnDef="response">
            <th mat-header-cell *matHeaderCellDef>{{ 'INTEGRATION.COL_RESPONSE' | translate }}</th>
            <td mat-cell *matCellDef="let row" class="text-xs">
              @if (row.response_status != null) {
                {{ row.response_status }}
              } @else {
                —
              }
            </td>
          </ng-container>
          <ng-container matColumnDef="created_at">
            <th mat-header-cell *matHeaderCellDef>{{ 'INTEGRATION.COL_CREATED_AT' | translate }}</th>
            <td mat-cell *matCellDef="let row" class="text-xs whitespace-nowrap">{{ row.created_at | date:'short' }}</td>
          </ng-container>
          <ng-container matColumnDef="detail">
            <th mat-header-cell *matHeaderCellDef>{{ 'INTEGRATION.COL_DETAIL' | translate }}</th>
            <td mat-cell *matCellDef="let row" class="text-xs truncate max-w-xs">
              {{ row.error_detail || row.response_body_snippet || '—' }}
            </td>
          </ng-container>
          <ng-container matColumnDef="actions">
            <th mat-header-cell *matHeaderCellDef class="text-right">{{ 'COMMON.ACTIONS' | translate }}</th>
            <td mat-cell *matCellDef="let row" class="text-right">
              <button
                mat-icon-button
                type="button"
                (click)="retryRow.emit(row)"
                [disabled]="!canRetry(row)"
                [matTooltip]="'INTEGRATION.RETRY' | translate"
              >
                <mat-icon>replay</mat-icon>
              </button>
            </td>
          </ng-container>
          <tr mat-header-row *matHeaderRowDef="deliveryColumns"></tr>
          <tr mat-row *matRowDef="let row; columns: deliveryColumns"></tr>
        </table>
        @if (!loadingLogs() && !deliveries().length) {
          <div class="text-xs text-muted py-4 text-center">{{ 'INTEGRATION.LOGS_EMPTY' | translate }}</div>
        }
      </div>
    </div>
  `,
})
export class IntegrationRoutingLogsComponent {
  readonly integrations = input.required<IntegrationEndpointResponse[]>();
  readonly deliveries = input.required<IntegrationDeliveryResponse[]>();
  readonly loadingLogs = input.required<boolean>();
  readonly selectedLogIntegrationId = input.required<string>();
  readonly selectedLogStatus = input.required<string>();
  readonly retryableCount = input.required<number>();
  readonly hasRetryable = input.required<boolean>();

  readonly refresh = output<void>();
  readonly retryFiltered = output<void>();
  readonly logIntegrationChange = output<string>();
  readonly logStatusChange = output<string>();
  readonly retryRow = output<IntegrationDeliveryResponse>();

  readonly deliveryColumns = [
    'endpoint',
    'status',
    'attempt',
    'response',
    'created_at',
    'detail',
    'actions',
  ];

  endpointName(endpointId: string): string {
    const row = this.integrations().find((it) => it.id === endpointId);
    return row?.name || endpointId;
  }

  canRetry(row: IntegrationDeliveryResponse): boolean {
    return deliveryCanRetry(row);
  }
}
