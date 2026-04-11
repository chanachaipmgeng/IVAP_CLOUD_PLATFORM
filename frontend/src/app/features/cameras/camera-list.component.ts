import { Component, inject, OnInit, signal } from '@angular/core';
import { MatTableModule } from '@angular/material/table';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatChipsModule } from '@angular/material/chips';
import { MatButtonToggleModule } from '@angular/material/button-toggle';
import { MatDialog } from '@angular/material/dialog';
import { CameraService } from '../../core/services/camera.service';
import { CameraResponse } from '../../core/models';
import { CameraDialogComponent } from './camera-dialog.component';

@Component({
  selector: 'app-camera-list',
  standalone: true,
  imports: [MatTableModule, MatButtonModule, MatIconModule, MatChipsModule, MatButtonToggleModule],
  templateUrl: './camera-list.component.html',
})
export class CameraListComponent implements OnInit {
  private cameraService = inject(CameraService);
  private dialog = inject(MatDialog);
  cameras = signal<CameraResponse[]>([]);
  viewMode = signal<'table' | 'grid'>('grid');
  displayedColumns = ['name', 'rtsp_url', 'is_active', 'actions'];

  ngOnInit(): void { this.loadCameras(); }

  loadCameras(): void {
    this.cameraService.list().subscribe({ next: (data) => this.cameras.set(data) });
  }

  openDialog(camera?: CameraResponse): void {
    this.dialog.open(CameraDialogComponent, { width: '550px', data: camera ?? null })
      .afterClosed().subscribe((result) => { if (result) this.loadCameras(); });
  }

  deleteCamera(id: string): void {
    this.cameraService.delete(id).subscribe({ next: () => this.loadCameras() });
  }
}
