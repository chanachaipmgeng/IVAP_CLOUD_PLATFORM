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
import { MatTooltipModule } from '@angular/material/tooltip';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { MatDialog, MatDialogRef } from '@angular/material/dialog';
import { ToastrService } from 'ngx-toastr';
import { CameraService, CameraPingResult } from '../../core/services/camera.service';
import { TokenService } from '../../core/services/token.service';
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
    MatTooltipModule,
    MatProgressSpinnerModule,
    CameraStreamPreviewComponent,
  ],
  templateUrl: './camera-list.component.html',
})
export class CameraListComponent implements OnInit {
  private cameraService = inject(CameraService);
  private tokenService = inject(TokenService);
  private dialog = inject(MatDialog);
  private toastr = inject(ToastrService);
  private router = inject(Router);
  cameras = signal<CameraResponse[]>([]);
  /** Client-side search / filter (name, description, stream URL, protocol, online status). */
  cameraSearchQuery = signal('');
  cameraProtocolFilter = signal<string>('');
  cameraStatusFilter = signal<'all' | 'active' | 'inactive'>('all');

  /** Map ของ camera_id → ping result — null = ยังไม่ได้ ping, undefined = กำลัง ping */
  cameraStatus = signal<Map<string, CameraPingResult | null | 'pinging'>>(new Map());
  pingLoading = signal(false);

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
        // reset ping status เมื่อโหลด cameras ใหม่
        this.cameraStatus.set(new Map());
      },
      error: (err) => this.toastr.error(err.error?.detail || 'Failed to load cameras', 'Error'),
    });
  }

  /** Ping กล้องทีละตัว */
  pingCamera(cam: CameraResponse): void {
    const companyId = this.tokenService.getCompanyId() ?? undefined;
    this.cameraStatus.update((map) => {
      const next = new Map(map);
      next.set(cam.id, 'pinging');
      return next;
    });
    this.cameraService.ping(cam.id, companyId).subscribe({
      next: (result) => {
        this.cameraStatus.update((map) => {
          const next = new Map(map);
          next.set(cam.id, result);
          return next;
        });
      },
      error: () => {
        this.cameraStatus.update((map) => {
          const next = new Map(map);
          next.set(cam.id, { online: false, latency_ms: null });
          return next;
        });
      },
    });
  }

  /** Ping กล้องทุกตัวพร้อมกัน (max 20) */
  pingAll(): void {
    const cameras = this.cameras();
    if (!cameras.length || this.pingLoading()) return;
    this.pingLoading.set(true);
    let remaining = cameras.length;
    cameras.forEach((cam) => this.pingCamera(cam));
    // ประมาณ 4s สำหรับทุก camera (timeout 3s + overhead)
    setTimeout(() => this.pingLoading.set(false), 4000);
  }

  /** Helper สำหรับ template — คืน ping result หรือ null */
  getPingStatus(camId: string): CameraPingResult | null | 'pinging' {
    return this.cameraStatus().get(camId) ?? null;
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
