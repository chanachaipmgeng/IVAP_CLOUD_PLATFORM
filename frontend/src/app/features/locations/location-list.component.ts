import { Component, inject, OnInit, signal } from '@angular/core';
import { MatTableModule } from '@angular/material/table';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatChipsModule } from '@angular/material/chips';
import { MatDialog } from '@angular/material/dialog';
import { LocationService } from '../../core/services/location.service';
import { LocationResponse } from '../../core/models';
import { LocationDialogComponent } from './location-dialog.component';

@Component({
  selector: 'app-location-list',
  standalone: true,
  imports: [MatTableModule, MatButtonModule, MatIconModule, MatChipsModule],
  templateUrl: './location-list.component.html',
})
export class LocationListComponent implements OnInit {
  private locationService = inject(LocationService);
  private dialog = inject(MatDialog);
  locations = signal<LocationResponse[]>([]);
  displayedColumns = ['name', 'address', 'is_active', 'actions'];

  ngOnInit(): void { this.loadLocations(); }

  loadLocations(): void {
    this.locationService.list().subscribe({ next: (data) => this.locations.set(data) });
  }

  openDialog(location?: LocationResponse): void {
    this.dialog.open(LocationDialogComponent, { width: '500px', data: location ?? null })
      .afterClosed().subscribe((result) => { if (result) this.loadLocations(); });
  }

  deleteLocation(id: string): void {
    this.locationService.delete(id).subscribe({ next: () => this.loadLocations() });
  }
}
