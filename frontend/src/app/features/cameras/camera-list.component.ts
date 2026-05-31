import { Component, computed, inject, OnInit, signal, DestroyRef } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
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
import { MatPaginatorModule, PageEvent } from '@angular/material/paginator';
import { Subject } from 'rxjs';
import { debounceTime, distinctUntilChanged } from 'rxjs/operators';
import { MatDialog, MatDialogRef } from '@angular/material/dialog';
import { ToastrService } from 'ngx-toastr';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { APP_DIALOG_DEFAULTS } from '../../core/dialog/app-dialog-defaults';
import { CameraService, CameraPingResult } from '../../core/services/camera.service';
import { TokenService } from '../../core/services/token.service';
import { CameraResponse } from '../../core/models';
import { CameraDialogComponent } from './camera-dialog.component';
import { CameraPreviewDialogComponent } from './camera-preview-dialog.component';
import { isDirectHttpPlayableStream } from '../../core/utils/camera-stream';
import { resolveApiMediaUrl } from '../../core/utils/api-media-url';
import { AppBadgeComponent } from '../../shared/components/app-badge/app-badge.component';
import { PingIndicatorComponent } from '../../shared/components/ping-indicator/ping-indicator.component';
import {
  DataTableToolbarComponent,
  DataTableColumn,
} from '../../shared/components/data-table-toolbar/data-table-toolbar.component';
import {
  ConfirmDialogComponent,
  ConfirmDialogData,
} from '../../shared/components/confirm-dialog/confirm-dialog.component';
import { SkeletonLoaderComponent } from '../../shared/components/skeleton-loader/skeleton-loader.component';
import { EmptyStateComponent } from '../../shared/components/empty-state/empty-state.component';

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
    MatPaginatorModule,
    AppBadgeComponent,
    PingIndicatorComponent,
    TranslateModule,
    DataTableToolbarComponent,
    SkeletonLoaderComponent,
    EmptyStateComponent,
  ],
  templateUrl: './camera-list.component.html',
})
export class CameraListComponent implements OnInit {
  private cameraService = inject(CameraService);
  private tokenService = inject(TokenService);
  private dialog = inject(MatDialog);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);
  private router = inject(Router);
  private destroyRef = inject(DestroyRef);
  cameras = signal<CameraResponse[]>([]);
  cameraSearchQuery = signal('');
  cameraProtocolFilter = signal<string>('');
  cameraStatusFilter = signal<'all' | 'active' | 'inactive'>('all');

  totalCameras = signal(0);
  pageIndex = signal(0);
  pageSize = signal(20);

  private searchSubject = new Subject<string>();

  /** Map ของ camera_id → ping result — null = ยังไม่ได้ ping, undefined = กำลัง ping */
  cameraStatus = signal<Map<string, CameraPingResult | null | 'pinging'>>(new Map());
  pingLoading = signal(false);
  loading = signal(false);

  protocolOptions = ['rtsp', 'rtmp', 'http', 'gb28181', 'browser', 'file'];

  filteredCameras = computed(() => this.cameras());

  viewMode = signal<'table' | 'grid'>(
    (localStorage.getItem('camera_view_mode') as 'table' | 'grid') || 'table',
  );
  readonly tableId = 'cameras';
  readonly tableColumns: DataTableColumn[] = [
    { id: 'name', labelKey: 'COMMON.NAME', required: true },
    { id: 'rtsp_url', labelKey: 'CAMERAS.STREAM_URL' },
    { id: 'is_active', labelKey: 'COMMON.STATUS' },
    { id: 'actions', labelKey: 'COMMON.ACTIONS', required: true },
  ];
  visibleColumns = signal<string[]>(['name', 'rtsp_url', 'is_active', 'actions']);
  displayedColumns = computed(() => {
    const v = this.visibleColumns();
    if (!v.length) return ['name', 'rtsp_url', 'is_active', 'actions'];
    return ['name', 'rtsp_url', 'is_active', 'actions'].filter(
      (id) => v.includes(id) || id === 'name' || id === 'actions',
    );
  });
  private previewDialogRef: MatDialogRef<CameraPreviewDialogComponent> | null = null;

  ngOnInit(): void {
    this.searchSubject.pipe(
      debounceTime(300),
      distinctUntilChanged(),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(q => {
      this.cameraSearchQuery.set(q);
      this.pageIndex.set(0);
      this.loadCameras();
    });
    this.loadCameras();
  }

  loadCameras(): void {
    const q = this.cameraSearchQuery().trim();
    const proto = this.cameraProtocolFilter();
    const st = this.cameraStatusFilter();
    const isActive = st === 'active' ? true : st === 'inactive' ? false : undefined;

    this.loading.set(true);
    this.cameraService.listPaged({
      skip: this.pageIndex() * this.pageSize(),
      limit: this.pageSize(),
      q: q || undefined,
      protocol: proto || undefined,
      is_active: isActive
    }).subscribe({
      next: (data) => {
        this.cameras.set(data.items);
        this.totalCameras.set(data.total);
        this.cameraStatus.set(new Map());
        this.loading.set(false);
        // ตรวจ connectivity อัตโนมัติหลังโหลด/บันทึก — ใช้ stream_url ล่าสุดจาก API
        if (data.items.some((c) => this.canPingCamera(c))) {
          queueMicrotask(() => this.pingAll());
        }
      },
      error: (err) => {
        this.loading.set(false);
        this.toastr.error(err.error?.detail || this.translate.instant('TOAST.CAMERA_LOAD_FAIL'), this.translate.instant('TOAST.ERROR'));
      },
    });
  }

  /** RTSP/HTTP เท่านั้น — browser/file ไม่ ping TCP */
  canPingCamera(cam: CameraResponse): boolean {
    const p = (cam.protocol || '').toLowerCase();
    return p !== 'browser' && p !== 'file';
  }

  /** Ping กล้องทีละตัว */
  pingCamera(cam: CameraResponse): void {
    if (!this.canPingCamera(cam)) return;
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
    const cameras = this.cameras().filter((c) => this.canPingCamera(c));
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
    this.dialog.open(CameraDialogComponent, { ...APP_DIALOG_DEFAULTS, data: camera ?? null })
      .afterClosed().subscribe((result) => { if (result) this.loadCameras(); });
  }

  onViewModeChange(ev: { value: string }): void {
    const mode = ev.value as 'table' | 'grid';
    this.viewMode.set(mode);
    localStorage.setItem('camera_view_mode', mode);
  }

  /** สตรีม http(s) เล่นในเบราว์เซอร์ได้โดยตรง — ใช้กับ logic อื่นถ้าจำเป็น */
  isDirectHttpCamera(cam: CameraResponse): boolean {
    return isDirectHttpPlayableStream(cam.stream_url, cam.protocol);
  }

  /** URL รูป snapshot บนการ์ด (จาก preview_image_url) */
  cameraPreviewImageUrl(cam: CameraResponse): string | null {
    return resolveApiMediaUrl(cam.preview_image_url);
  }

  /** เบลอ snapshot + แสดงไอคอนเมื่อกล้องปิดใช้งานหรือ ping ไม่ผ่าน */
  isCameraPreviewOffline(cam: CameraResponse): boolean {
    if (!cam.is_active) return true;
    const ps = this.getPingStatus(cam.id);
    if (ps && ps !== 'pinging' && typeof ps === 'object' && !ps.online) return true;
    return false;
  }

  onCameraSearchInput(ev: Event): void {
    this.searchSubject.next((ev.target as HTMLInputElement).value);
  }

  onFilterChange(): void {
    this.pageIndex.set(0);
    this.loadCameras();
  }

  onPageChange(ev: PageEvent): void {
    this.pageIndex.set(ev.pageIndex);
    this.pageSize.set(ev.pageSize);
    this.loadCameras();
  }

  /** มุมมองตาราง: เปิด dialog พรีวิว — ถ้ามี dialog ค้างอยู่จะปิดก่อน */
  openPreviewDialog(cam: CameraResponse, ev: Event): void {
    ev.stopPropagation();
    ev.preventDefault();
    this.previewDialogRef?.close();
    const ref = this.dialog.open(CameraPreviewDialogComponent, {
      ...APP_DIALOG_DEFAULTS,
      data: cam,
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
    const data: ConfirmDialogData = {
      title: this.translate.instant('CONFIRM_DIALOG.DELETE_CAMERA_TITLE'),
      message: this.translate.instant('CONFIRM_DIALOG.DELETE_CAMERA_MESSAGE'),
      confirmText: this.translate.instant('CONFIRM_DIALOG.BTN_DELETE'),
      cancelText: this.translate.instant('CONFIRM_DIALOG.BTN_CANCEL'),
      color: 'warn',
      icon: 'delete_forever',
    };
    this.dialog
      .open(ConfirmDialogComponent, { ...APP_DIALOG_DEFAULTS, data })
      .afterClosed()
      .subscribe((confirmed) => {
        if (!confirmed) return;
        this.cameraService.delete(id).subscribe({
          next: () => {
            this.toastr.success(
              this.translate.instant('TOAST.CAMERA_DELETED'),
              this.translate.instant('TOAST.SUCCESS'),
            );
            this.loadCameras();
          },
          error: (err) =>
            this.toastr.error(
              err.error?.detail || this.translate.instant('TOAST.CAMERA_DELETE_FAIL'),
              this.translate.instant('TOAST.ERROR'),
            ),
        });
      });
  }
}
