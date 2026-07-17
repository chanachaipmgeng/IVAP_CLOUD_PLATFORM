import { Component, inject, OnInit, signal } from '@angular/core';
import { DatePipe, DecimalPipe, SlicePipe } from '@angular/common';
import { MatTableModule } from '@angular/material/table';
import { MatIconModule } from '@angular/material/icon';
import { MatButtonModule } from '@angular/material/button';
import { ToastrService } from 'ngx-toastr';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { AppBadgeComponent } from '@app/shared/components/app-badge/app-badge.component';
import { SkeletonLoaderComponent } from '@app/shared/components/skeleton-loader/skeleton-loader.component';
import { EmptyStateComponent } from '@app/shared/components/empty-state/empty-state.component';
import {
  EnterpriseFeaturesService,
  DriftAlert,
} from '@app/core/services/enterprise-features.service';
import { AiStudioSectionHeaderComponent } from '@app/features/ai-studio/ai-studio-section-header.component';

@Component({
  selector: 'app-drift-alerts',
  standalone: true,
  host: { class: 'ivap-m3-native block' },
  imports: [
    DatePipe,
    DecimalPipe,
    SlicePipe,
    MatTableModule,
    MatIconModule,
    MatButtonModule,
    TranslateModule,
    AppBadgeComponent,
    SkeletonLoaderComponent,
    EmptyStateComponent,
    AiStudioSectionHeaderComponent,
  ],
  templateUrl: './drift-alerts.component.html',
})
export class DriftAlertsComponent implements OnInit {
  private enterpriseService = inject(EnterpriseFeaturesService);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);

  columns = ['pipeline', 'alert_type', 'metric', 'timestamp', 'actions'];
  alerts = signal<DriftAlert[]>([]);
  loading = signal(true);

  ngOnInit(): void {
    this.loadAlerts();
  }

  loadAlerts(): void {
    this.loading.set(true);
    this.enterpriseService.getDriftAlerts().subscribe({
      next: (res) => {
        this.alerts.set(res.items);
        this.loading.set(false);
      },
      error: () => {
        this.alerts.set([]);
        this.loading.set(false);
        this.toastr.error(this.translate.instant('TOAST.ERROR'));
      },
    });
  }

  acknowledge(id: string): void {
    this.enterpriseService.acknowledgeDriftAlert(id).subscribe({
      next: () => this.loadAlerts(),
      error: (err) =>
        this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR')),
    });
  }

  resolve(id: string): void {
    this.enterpriseService.resolveDriftAlert(id).subscribe({
      next: () => this.loadAlerts(),
      error: (err) =>
        this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR')),
    });
  }
}
