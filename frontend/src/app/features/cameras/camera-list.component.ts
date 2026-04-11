import { Component, inject, OnInit } from '@angular/core';
import { MatTableModule } from '@angular/material/table';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatChipsModule } from '@angular/material/chips';
import { CameraService } from '../../core/services/camera.service';
import { CameraResponse } from '../../core/models';

@Component({
  selector: 'app-camera-list',
  standalone: true,
  imports: [MatTableModule, MatButtonModule, MatIconModule, MatChipsModule],
  templateUrl: './camera-list.component.html',
})
export class CameraListComponent implements OnInit {
  private cameraService = inject(CameraService);
  cameras: CameraResponse[] = [];
  displayedColumns = ['name', 'rtsp_url', 'is_active', 'actions'];

  ngOnInit(): void {
    this.cameraService.list().subscribe({
      next: (data) => (this.cameras = data),
    });
  }
}
