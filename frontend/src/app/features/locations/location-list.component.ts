import { Component, inject, OnInit, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { MatTableModule } from '@angular/material/table';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatChipsModule } from '@angular/material/chips';
import { MatDialog } from '@angular/material/dialog';
import { APP_DIALOG_DEFAULTS } from '../../core/dialog/app-dialog-defaults';
import { ToastrService } from 'ngx-toastr';
import { LocationService } from '../../core/services/location.service';
import { LocationResponse } from '../../core/models';
import { LocationDialogComponent } from './location-dialog.component';

@Component({
  selector: 'app-location-list',
  standalone: true,
  imports: [RouterLink, MatTableModule, MatButtonModule, MatIconModule, MatChipsModule],
  templateUrl: './location-list.component.html',
})
export class LocationListComponent implements OnInit {
  private locationService = inject(LocationService);
  private dialog = inject(MatDialog);
  private toastr = inject(ToastrService);
  locations = signal<LocationResponse[]>([]);
  displayedColumns = ['name', 'address', 'is_active', 'actions'];

  ngOnInit(): void { this.loadLocations(); }

  loadLocations(): void {
    this.locationService.list().subscribe({
      next: (data) => this.locations.set(data),
      error: (err) => this.toastr.error(err.error?.detail || 'Failed to load locations', 'Error'),
    });
  }

  openDialog(location?: LocationResponse): void {
    this.dialog.open(LocationDialogComponent, { ...APP_DIALOG_DEFAULTS, data: location ?? null })
      .afterClosed().subscribe((result) => { if (result) this.loadLocations(); });
  }

  deleteLocation(id: string): void {
    if (!confirm('Are you sure you want to delete this location?')) return;
    this.locationService.delete(id).subscribe({
      next: () => { this.toastr.success('Location deleted', 'Success'); this.loadLocations(); },
      error: (err) => this.toastr.error(err.error?.detail || 'Failed to delete location', 'Error'),
    });
  }
}
