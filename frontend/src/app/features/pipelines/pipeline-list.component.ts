import { Component, computed, DestroyRef, inject, OnInit, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { SlicePipe } from '@angular/common';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { MatTableModule } from '@angular/material/table';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatChipsModule } from '@angular/material/chips';
import { MatTooltipModule } from '@angular/material/tooltip';
import { MatDialog } from '@angular/material/dialog';
import { ToastrService } from 'ngx-toastr';
import { TranslateModule } from '@ngx-translate/core';
import { PipelineService } from '../../core/services/pipeline.service';
import { PipelineResponse } from '../../core/models';
import { PipelineDialogComponent, PipelineDialogData } from './pipeline-dialog.component';
import { ConfirmDialogComponent, ConfirmDialogData } from '../../shared/components/confirm-dialog/confirm-dialog.component';

@Component({
  selector: 'app-pipeline-list',
  standalone: true,
  imports: [
    SlicePipe,
    RouterLink,
    MatTableModule,
    MatButtonModule,
    MatIconModule,
    MatChipsModule,
    MatTooltipModule,
    TranslateModule,
  ],
  templateUrl: './pipeline-list.component.html',
})
export class PipelineListComponent implements OnInit {
  private pipelineService = inject(PipelineService);
  private dialog = inject(MatDialog);
  private toastr = inject(ToastrService);
  private route = inject(ActivatedRoute);
  private router = inject(Router);
  private destroyRef = inject(DestroyRef);
  pipelines = signal<PipelineResponse[]>([]);
  displayedColumns = ['pipeline', 'stream', 'location', 'status', 'actions'];

  runningCount = computed(() => this.pipelines().filter((p) => p.status === 'running').length);
  stoppedCount = computed(() => this.pipelines().filter((p) => p.status !== 'running').length);

  /** Main title: camera → model, or short id if names missing. */
  primaryLabel(row: PipelineResponse): string {
    if (row.camera_name && row.model_name) {
      return `${row.camera_name} → ${row.model_name}`;
    }
    if (row.camera_name) return row.camera_name;
    if (row.model_name) return row.model_name;
    return row.id;
  }

  truncateUrl(url: string | null | undefined, max = 44): string {
    if (!url) return '—';
    const t = url.trim();
    if (t.length <= max) return t;
    return `${t.slice(0, max)}…`;
  }

  ngOnInit(): void { this.loadPipelines(); }

  loadPipelines(): void {
    this.pipelineService.list().subscribe({
      next: (data) => {
        this.pipelines.set(data);
        this._openFromQueryParamsIfNeeded(data);
      },
      error: (err) => this.toastr.error(err.error?.detail || 'Failed to load pipelines', 'Error'),
    });
  }

  /** Deep-link from Cameras: ``/app/pipelines?camera_id=&openRoi=1`` or ``?newPipelineCamera=``. */
  private _openFromQueryParamsIfNeeded(data: PipelineResponse[]): void {
    const q = this.route.snapshot.queryParamMap;
    const camId = q.get('camera_id')?.trim();
    const openRoi = q.get('openRoi') === '1' || q.get('openRoi') === 'true';
    const newCam = q.get('newPipelineCamera')?.trim();
    if (!camId && !newCam) return;

    const clearQs = () =>
      this.router.navigate([], {
        relativeTo: this.route,
        queryParams: {},
        replaceUrl: true,
      });

    if (camId) {
      const pl = data.find((p) => p.camera_id === camId);
      if (pl) {
        clearQs();
        this.openDialog(pl, { focusRoi: openRoi });
      } else {
        clearQs();
        this.toastr.warning(
          'ยังไม่มี pipeline สำหรับกล้องนี้ — สร้าง pipeline แล้วจึงตั้งค่า ROI ได้',
          'ROI / Pipeline',
        );
        this.openDialog(undefined, { defaultCameraId: camId });
      }
      return;
    }

    if (newCam) {
      clearQs();
      this.openDialog(undefined, { defaultCameraId: newCam });
    }
  }

  /** Row click opens live only for running pipelines (actions column stops propagation). */
  onPipelineRowClick(row: PipelineResponse): void {
    if (row.status !== 'running') return;
    void this.router.navigate(['/app', 'live', row.id], { queryParamsHandling: 'merge' });
  }

  openDialog(
    pipeline?: PipelineResponse,
    opts?: { focusRoi?: boolean; defaultCameraId?: string | null },
  ): void {
    let data: PipelineDialogData = pipeline ?? null;
    if (pipeline && opts?.focusRoi) {
      data = { pipeline, focusRoi: true };
    } else if (!pipeline && opts?.defaultCameraId) {
      data = { pipeline: null, defaultCameraId: opts.defaultCameraId };
    }
    this.dialog
      .open(PipelineDialogComponent, { width: 'min(800px, 96vw)', maxWidth: '96vw', data })
      .afterClosed()
      .subscribe((result) => {
        if (result) this.loadPipelines();
      });
  }

  startPipeline(id: string): void {
    this.pipelineService.start(id).subscribe({
      next: () => { this.toastr.success('Pipeline started', 'Success'); this.loadPipelines(); },
      error: (err) => this.toastr.error(err.error?.detail || 'Failed to start pipeline', 'Error'),
    });
  }

  stopPipeline(id: string): void {
    this.pipelineService.stop(id).subscribe({
      next: () => { this.toastr.success('Pipeline stopped', 'Success'); this.loadPipelines(); },
      error: (err) => this.toastr.error(err.error?.detail || 'Failed to stop pipeline', 'Error'),
    });
  }

  deletePipeline(pipeline: PipelineResponse): void {
    const isRunning = pipeline.status === 'running';
    const data: ConfirmDialogData = {
      title: 'ลบ Pipeline',
      message: isRunning
        ? `Pipeline นี้กำลัง Running อยู่ — ระบบจะหยุด Worker โดยอัตโนมัติก่อนลบ\n\nคุณแน่ใจหรือไม่?`
        : 'คุณแน่ใจหรือไม่ว่าต้องการลบ Pipeline นี้? การกระทำนี้ไม่สามารถยกเลิกได้',
      confirmText: 'ลบ',
      cancelText: 'ยกเลิก',
      color: 'warn',
      icon: 'delete_forever',
    };
    this.dialog
      .open(ConfirmDialogComponent, { width: '400px', data })
      .afterClosed()
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe((confirmed) => {
        if (!confirmed) return;
        this.pipelineService.delete(pipeline.id).subscribe({
          next: () => {
            this.toastr.success('Pipeline ถูกลบเรียบร้อยแล้ว', 'Success');
            this.loadPipelines();
          },
          error: (err) => this.toastr.error(err.error?.detail || 'Failed to delete pipeline', 'Error'),
        });
      });
  }
}
