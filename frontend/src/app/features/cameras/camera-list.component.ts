import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { Router } from '@angular/router';
import { MatTableModule } from '@angular/material/table';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatChipsModule } from '@angular/material/chips';
import { MatButtonToggleModule } from '@angular/material/button-toggle';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { MatDialog, MatDialogRef } from '@angular/material/dialog';
import { ToastrService } from 'ngx-toastr';
import { CameraService } from '../../core/services/camera.service';
import { CameraResponse } from '../../core/models';
import { CameraDialogComponent } from './camera-dialog.component';
import { CameraPreviewDialogComponent } from './camera-preview-dialog.component';
import { CameraStreamPreviewComponent } from './camera-stream-preview.component';

@Component({
  selector: 'app-camera-list',
  standalone: true,
  imports: [
    MatTableModule,
    MatButtonModule,
    MatIconModule,
    MatChipsModule,
    MatButtonToggleModule,
    MatFormFieldModule,
    MatInputModule,
    MatSelectModule,
    CameraStreamPreviewComponent,
  ],
  templateUrl: './camera-list.component.html',
})
export class CameraListComponent implements OnInit {
  private cameraService = inject(CameraService);
  private dialog = inject(MatDialog);
  private toastr = inject(ToastrService);
  private router = inject(Router);
  cameras = signal<CameraResponse[]>([]);
  /** Client-side search / filter (name, description, stream URL, protocol, online status). */
  cameraSearchQuery = signal('');
  cameraProtocolFilter = signal<string>('');
  cameraStatusFilter = signal<'all' | 'active' | 'inactive'>('all');

  protocolOptions = computed(() => {
    const set = new Set(this.cameras().map((c) => c.protocol));
    return [...set].sort();
  });

  filteredCameras = computed(() => {
    let rows = this.cameras();
    const q = this.cameraSearchQuery().trim().toLowerCase();
    if (q) {
      rows = rows.filter(
        (c) =>
          c.name.toLowerCase().includes(q) ||
          (c.description ?? '').toLowerCase().includes(q) ||
          c.stream_url.toLowerCase().includes(q),
      );
    }
    const proto = this.cameraProtocolFilter();
    if (proto) {
      rows = rows.filter((c) => c.protocol === proto);
    }
    const st = this.cameraStatusFilter();
    if (st === 'active') {
      rows = rows.filter((c) => c.is_active);
    } else if (st === 'inactive') {
      rows = rows.filter((c) => !c.is_active);
    }
    return rows;
  });

  viewMode = signal<'table' | 'grid'>('grid');
  displayedColumns = ['name', 'rtsp_url', 'is_active', 'actions'];
  /** การ์ดที่กำลังแสดงพรีวิวแบบ inline (grid) — ทีละใบ */
  inlinePreviewCameraId = signal<string | null>(null);
  private previewDialogRef: MatDialogRef<CameraPreviewDialogComponent> | null = null;

  ngOnInit(): void { this.loadCameras(); }

  loadCameras(): void {
    this.cameraService.list().subscribe({
      next: (data) => {
        this.cameras.set(data);
        const open = this.inlinePreviewCameraId();
        if (open && !data.some((c) => c.id === open)) {
          this.inlinePreviewCameraId.set(null);
        }
      },
      error: (err) => this.toastr.error(err.error?.detail || 'Failed to load cameras', 'Error'),
    });
  }

  openDialog(camera?: CameraResponse): void {
    this.dialog.open(CameraDialogComponent, { width: '550px', data: camera ?? null })
      .afterClosed().subscribe((result) => { if (result) this.loadCameras(); });
  }

  onViewModeChange(ev: { value: string }): void {
    this.viewMode.set(ev.value as 'table' | 'grid');
    this.inlinePreviewCameraId.set(null);
  }

  onCameraSearchInput(ev: Event): void {
    this.cameraSearchQuery.set((ev.target as HTMLInputElement).value);
  }

  toggleInlinePreview(cam: CameraResponse, ev: Event): void {
    ev.stopPropagation();
    ev.preventDefault();
    if (this.inlinePreviewCameraId() === cam.id) {
      this.inlinePreviewCameraId.set(null);
    } else {
      this.inlinePreviewCameraId.set(cam.id);
    }
  }

  collapseInlinePreview(ev: Event): void {
    ev.stopPropagation();
    ev.preventDefault();
    this.inlinePreviewCameraId.set(null);
  }

  /** มุมมองตาราง: เปิด dialog พรีวิว — ถ้ามี dialog ค้างอยู่จะปิดก่อน */
  openPreviewDialog(cam: CameraResponse, ev: Event): void {
    ev.stopPropagation();
    ev.preventDefault();
    this.inlinePreviewCameraId.set(null);
    this.previewDialogRef?.close();
    const ref = this.dialog.open(CameraPreviewDialogComponent, {
      width: 'min(560px, 96vw)',
      maxHeight: '90vh',
      data: cam,
      autoFocus: false,
    });
    this.previewDialogRef = ref;
    ref.afterClosed().subscribe(() => {
      if (this.previewDialogRef === ref) {
        this.previewDialogRef = null;
      }
    });
  }

  /** ไปหน้า Pipelines เพื่อตั้งค่า ROI ของ pipeline ที่ผูกกล้องนี้ (หรือสร้าง pipeline ใหม่) */
  openRoiForCamera(cam: CameraResponse, ev: Event): void {
    ev.stopPropagation();
    ev.preventDefault();
    void this.router.navigate(['/app/pipelines'], {
      queryParams: { camera_id: cam.id, openRoi: '1' },
    });
  }

  deleteCamera(id: string): void {
    if (!confirm('Are you sure you want to delete this camera?')) return;
    this.cameraService.delete(id).subscribe({
      next: () => { this.toastr.success('Camera deleted', 'Success'); this.loadCameras(); },
      error: (err) => this.toastr.error(err.error?.detail || 'Failed to delete camera', 'Error'),
    });
  }
}
