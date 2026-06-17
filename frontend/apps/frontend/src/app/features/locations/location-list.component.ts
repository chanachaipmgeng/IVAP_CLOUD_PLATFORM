import { Component, inject, OnInit, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { MatTableModule } from '@angular/material/table';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatChipsModule } from '@angular/material/chips';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { MatTooltipModule } from '@angular/material/tooltip';
import { MatDialog } from '@angular/material/dialog';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { ToastrService } from 'ngx-toastr';
import { APP_M3_DIALOG_DEFAULTS } from '../../core/dialog/app-dialog-defaults';
import { LocationService } from '../../core/services/location.service';
import { LocationResponse } from '../../core/models';
import {
  ConfirmDialogComponent,
  ConfirmDialogData,
} from '../../shared/components/confirm-dialog/confirm-dialog.component';
import { LocationDialogComponent } from './location-dialog.component';
import { SkeletonLoaderComponent } from '../../shared/components/skeleton-loader/skeleton-loader.component';
import { EmptyStateComponent } from '../../shared/components/empty-state/empty-state.component';
import { PageHeaderComponent } from '@app/shared/components/page-header/page-header.component';

@Component({
  selector: 'app-location-list',
  standalone: true,
  host: { class: 'ivap-m3-native block' },
  imports: [
    RouterLink,
    MatTableModule,
    MatButtonModule,
    MatIconModule,
    MatChipsModule,
    MatProgressBarModule,
    MatTooltipModule,
    TranslateModule,
    PageHeaderComponent,
    SkeletonLoaderComponent,
    EmptyStateComponent,
  ],
  templateUrl: './location-list.component.html',
})
export class LocationListComponent implements OnInit {
  private locationService = inject(LocationService);
  private dialog = inject(MatDialog);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);
  locations = signal<LocationResponse[]>([]);
  loading = signal(false);
  displayedColumns = ['name', 'address', 'is_active', 'actions'];

  ngOnInit(): void {
    this.loadLocations();
  }

  loadLocations(): void {
    this.loading.set(true);
    this.locationService.list().subscribe({
      next: (data) => {
        this.locations.set(data);
        this.loading.set(false);
      },
      error: (err) => {
        this.toastr.error(
          err.error?.detail || this.translate.instant('TOAST.ERROR'),
          this.translate.instant('TOAST.ERROR'),
        );
        this.loading.set(false);
      },
    });
  }

  openDialog(location?: LocationResponse): void {
    this.dialog
      .open(LocationDialogComponent, { ...APP_M3_DIALOG_DEFAULTS, data: location ?? null })
      .afterClosed()
      .subscribe((result) => {
        if (result) this.loadLocations();
      });
  }

  deleteLocation(id: string): void {
    const data: ConfirmDialogData = {
      title: this.translate.instant('CONFIRM_DIALOG.DELETE_LOCATION_TITLE'),
      message: this.translate.instant('CONFIRM_DIALOG.DELETE_LOCATION_MESSAGE'),
      confirmText: this.translate.instant('CONFIRM_DIALOG.BTN_DELETE'),
      cancelText: this.translate.instant('CONFIRM_DIALOG.BTN_CANCEL'),
      color: 'warn',
      icon: 'delete_forever',
    };
    this.dialog
      .open(ConfirmDialogComponent, { ...APP_M3_DIALOG_DEFAULTS, data })
      .afterClosed()
      .subscribe((confirmed) => {
        if (!confirmed) return;
        this.locationService.delete(id).subscribe({
          next: () => {
            this.toastr.success(
              this.translate.instant('TOAST.LOCATION_DELETED'),
              this.translate.instant('TOAST.SUCCESS'),
            );
            this.loadLocations();
          },
          error: (err) =>
            this.toastr.error(
              err.error?.detail || this.translate.instant('TOAST.LOCATION_DELETE_FAIL'),
              this.translate.instant('TOAST.ERROR'),
            ),
        });
      });
  }
}
