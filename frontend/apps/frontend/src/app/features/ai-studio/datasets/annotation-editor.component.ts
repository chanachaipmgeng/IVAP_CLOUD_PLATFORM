/**
 * Phase 2.1 — In-browser bbox annotation editor.
 *
 * Loads one DatasetImage at a time, allows draw / move / delete bbox via
 * pointer events on a <canvas>, picks class from a dropdown, then PATCHes
 * `/ai-studio/dataset-images/{id}/annotations`. The backend mirrors the
 * labels to a YOLO `.txt` so the training worker can consume them as-is.
 *
 * The editor purposely keeps state minimal — heavy annotation editing should
 * eventually use CVAT (out-of-scope, phase 5+).
 */
import { CommonModule } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  ElementRef,
  computed,
  effect,
  inject,
  signal,
  viewChild,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { MatSelectModule } from '@angular/material/select';
import { MatTooltipModule } from '@angular/material/tooltip';
import { ActivatedRoute, Router } from '@angular/router';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { ToastrService } from 'ngx-toastr';
import { AIStudioService } from '@app/core/services/ai-studio.service';
import {
  BBoxAnnotation,
  DatasetDetailResponse,
  DatasetImageResponse,
} from '@app/core/models';
import { ChartThemeService } from '@app/core/services/chart-theme.service';
import { IvapFormFieldDirective } from '@app/shared/components/ivap-form-field/ivap-form-field.directive';
import { DetailHeaderComponent } from '@app/shared/components/detail-header/detail-header.component';

interface EditorBox {
  id: number;
  classId: number;
  className: string;
  // Normalized 0-1 (x, y top-left + w, h)
  x: number;
  y: number;
  w: number;
  h: number;
}

@Component({
  selector: 'app-annotation-editor',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: {
    class: 'ivap-m3-native block',
    '(document:keydown.delete)': 'deleteSelected()',
    '(document:keydown.backspace)': 'deleteSelected()',
  },
  imports: [
    CommonModule,
    FormsModule,
    TranslateModule,
    MatButtonModule,
    MatIconModule,
    MatFormFieldModule,
    IvapFormFieldDirective,
    MatInputModule,
    MatSelectModule,
    MatTooltipModule,
    MatProgressSpinnerModule,
    DetailHeaderComponent,
  ],
  templateUrl: './annotation-editor.component.html',
})
export class AnnotationEditorComponent {
  private route = inject(ActivatedRoute);
  private router = inject(Router);
  private studio = inject(AIStudioService);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);
  private chartTheme = inject(ChartThemeService);

  readonly canvasRef = viewChild<ElementRef<HTMLCanvasElement>>('drawCanvas');

  readonly datasetId = signal<string>('');
  readonly imageIndex = signal<number>(0);
  readonly dataset = signal<DatasetDetailResponse | null>(null);
  readonly loading = signal<boolean>(true);
  readonly saving = signal<boolean>(false);

  // Available class options (derived from existing annotations + manual add)
  readonly classes = signal<{ id: number; name: string }[]>([]);
  readonly currentClass = signal<number>(0);
  readonly newClassName = signal<string>('');

  readonly boxes = signal<EditorBox[]>([]);
  readonly selectedBoxId = signal<number | null>(null);

  // Image natural size for canvas
  readonly naturalW = signal<number>(0);
  readonly naturalH = signal<number>(0);

  readonly currentImage = computed<DatasetImageResponse | null>(() => {
    const ds = this.dataset();
    if (!ds || !ds.images.length) return null;
    return ds.images[Math.min(this.imageIndex(), ds.images.length - 1)] ?? null;
  });

  readonly imageCount = computed(() => this.dataset()?.images.length ?? 0);
  readonly imageSrc = signal<string>('');
  private objectUrl = '';

  // Drawing state — using class-level vars (not signals) for high-frequency pointer events
  private drawingNew: EditorBox | null = null;
  private dragMode: 'create' | 'move' | 'resize-br' | null = null;
  private dragStart: { x: number; y: number; origBox?: EditorBox } | null = null;
  private nextBoxId = 1;

  constructor() {
    this.route.paramMap.subscribe((pm) => {
      const id = pm.get('id') ?? '';
      const idx = Number(pm.get('imageIndex') ?? '0');
      this.datasetId.set(id);
      this.imageIndex.set(Number.isFinite(idx) ? Math.max(0, idx) : 0);
      this.loadDataset();
    });

    // Re-render canvas whenever the current image changes
    effect(() => {
      const img = this.currentImage();
      if (img) this.loadAndRender(img);
    });
  }

  private loadDataset(): void {
    const id = this.datasetId();
    if (!id) return;
    this.loading.set(true);
    this.studio.getDataset(id).subscribe({
      next: (ds) => {
        this.dataset.set(ds);
        this.loading.set(false);
        this.studio.getDatasetClasses(id).subscribe({
          next: (payload) => {
            const names = payload.names ?? [];
            if (names.length) {
              this.classes.set(names.map((name, index) => ({ id: index, name })));
            }
          },
        });
      },
      error: (err) => {
        this.loading.set(false);
        this.toastr.error(err?.error?.detail ?? this.translate.instant('TOAST.ERROR'));
      },
    });
  }

  private loadAndRender(img: DatasetImageResponse): void {
    const c = this.canvasRef()?.nativeElement;
    if (!c) return;
    const ctx = c.getContext('2d');
    if (!ctx) return;
    this.studio.getDatasetImageFile(img.id).subscribe({
      next: (blob) => {
        if (this.objectUrl) URL.revokeObjectURL(this.objectUrl);
        this.objectUrl = URL.createObjectURL(blob);
        this.imageSrc.set(this.objectUrl);
        this.renderLoadedImage(img, this.objectUrl);
      },
      error: () => this.toastr.error(this.translate.instant('AI_STUDIO.ANNOTATE_LOAD_FAIL')),
    });
  }

  private renderLoadedImage(img: DatasetImageResponse, url: string): void {
    const c = this.canvasRef()?.nativeElement;
    if (!c) return;
    const el = new Image();
    el.onload = () => {
      this.naturalW.set(el.naturalWidth);
      this.naturalH.set(el.naturalHeight);
      const maxW = 960;
      const scale = Math.min(1, maxW / Math.max(1, el.naturalWidth));
      c.width = Math.round(el.naturalWidth * scale);
      c.height = Math.round(el.naturalHeight * scale);

      // Load existing annotations
      const existing: EditorBox[] = [];
      const classSet = new Map<number, string>();
      const raw = img.annotations ?? null;
      let bboxes: BBoxAnnotation[] = [];
      if (raw && typeof raw === 'object' && 'bboxes' in raw) {
        bboxes = ((raw as { bboxes?: BBoxAnnotation[] }).bboxes ?? []) as BBoxAnnotation[];
      }
      for (const b of bboxes) {
        const [x, y, w, h] = b.bbox ?? [0, 0, 0, 0];
        const cid = Number(b.class_id ?? 0);
        const cname = String(b.class_name ?? `class_${cid}`);
        classSet.set(cid, cname);
        existing.push({ id: this.nextBoxId++, classId: cid, className: cname, x, y, w, h });
      }
      // Backfill class list
      const merged = new Map(this.classes().map((c) => [c.id, c.name] as [number, string]));
      for (const [k, v] of classSet) merged.set(k, v);
      if (merged.size === 0) merged.set(0, 'class_0');
      this.classes.set([...merged.entries()].map(([id, name]) => ({ id, name })));
      if (existing.length) this.currentClass.set(existing[0].classId);

      this.boxes.set(existing);
      this.selectedBoxId.set(null);
      this.renderAll(el);
    };
    el.onerror = () => this.toastr.error(this.translate.instant('AI_STUDIO.ANNOTATE_LOAD_FAIL'));
    el.src = url;
  }

  private renderAll(img: HTMLImageElement): void {
    const c = this.canvasRef()?.nativeElement;
    if (!c) return;
    const ctx = c.getContext('2d');
    if (!ctx) return;
    ctx.clearRect(0, 0, c.width, c.height);
    ctx.drawImage(img, 0, 0, c.width, c.height);

    const palette = this.chartTheme.palette;
    const fallbackPalette = palette && palette.length > 0 ? palette : ['#06b6d4', '#8b5cf6', '#22c55e', '#ef4444', '#f97316', '#3b82f6'];
    for (const b of this.boxes()) {
      const color = fallbackPalette[b.classId % fallbackPalette.length];
      ctx.strokeStyle = color;
      ctx.lineWidth = b.id === this.selectedBoxId() ? 3 : 2;
      ctx.setLineDash(b.id === this.selectedBoxId() ? [4, 2] : []);
      const x = b.x * c.width;
      const y = b.y * c.height;
      const w = b.w * c.width;
      const h = b.h * c.height;
      ctx.strokeRect(x, y, w, h);
      ctx.setLineDash([]);
      // Label
      ctx.fillStyle = color;
      ctx.font = '13px sans-serif';
      const label = `${b.className} (${b.classId})`;
      const m = ctx.measureText(label);
      const py = y > 18 ? y - 4 : y + 14;
      ctx.fillRect(x, py - 12, m.width + 6, 14);
      ctx.fillStyle =
        getComputedStyle(document.documentElement).getPropertyValue('--btn-on-accent-fg').trim() || '#0a0e17';
      ctx.fillText(label, x + 3, py);
    }
  }

  // ── Pointer interactions ───────────────────────────────────────────────
  onPointerDown(ev: PointerEvent): void {
    const c = this.canvasRef()?.nativeElement;
    if (!c) return;
    const rect = c.getBoundingClientRect();
    const nx = (ev.clientX - rect.left) / rect.width;
    const ny = (ev.clientY - rect.top) / rect.height;
    // Hit test existing box (top-most first)
    for (let i = this.boxes().length - 1; i >= 0; i--) {
      const b = this.boxes()[i];
      if (nx >= b.x && nx <= b.x + b.w && ny >= b.y && ny <= b.y + b.h) {
        // Bottom-right resize handle (12px in canvas pixels)
        const handleX = (b.x + b.w) * c.width;
        const handleY = (b.y + b.h) * c.height;
        const px = (ev.clientX - rect.left);
        const py = (ev.clientY - rect.top);
        if (Math.abs(px - handleX) < 14 && Math.abs(py - handleY) < 14) {
          this.dragMode = 'resize-br';
        } else {
          this.dragMode = 'move';
        }
        this.selectedBoxId.set(b.id);
        this.dragStart = { x: nx, y: ny, origBox: { ...b } };
        this.refreshRender();
        return;
      }
    }
    // Otherwise — draw new
    this.dragMode = 'create';
    this.dragStart = { x: nx, y: ny };
    const cls = this.classes().find((c) => c.id === this.currentClass()) ?? { id: 0, name: 'class_0' };
    this.drawingNew = {
      id: this.nextBoxId++,
      classId: cls.id,
      className: cls.name,
      x: nx,
      y: ny,
      w: 0,
      h: 0,
    };
  }

  onPointerMove(ev: PointerEvent): void {
    if (!this.dragMode || !this.dragStart) return;
    const c = this.canvasRef()?.nativeElement;
    if (!c) return;
    const rect = c.getBoundingClientRect();
    const nx = (ev.clientX - rect.left) / rect.width;
    const ny = (ev.clientY - rect.top) / rect.height;

    if (this.dragMode === 'create' && this.drawingNew) {
      const x = Math.min(this.dragStart.x, nx);
      const y = Math.min(this.dragStart.y, ny);
      const w = Math.abs(nx - this.dragStart.x);
      const h = Math.abs(ny - this.dragStart.y);
      this.drawingNew = { ...this.drawingNew, x, y, w, h };
      // Temporarily render
      const arr = [...this.boxes().filter((b) => b.id !== this.drawingNew!.id), this.drawingNew];
      this.boxes.set(arr);
      this.refreshRender();
      return;
    }

    if (this.dragMode === 'move' && this.dragStart.origBox) {
      const dx = nx - this.dragStart.x;
      const dy = ny - this.dragStart.y;
      const arr = this.boxes().map((b) =>
        b.id === this.selectedBoxId()
          ? {
              ...b,
              x: Math.max(0, Math.min(1 - b.w, (this.dragStart!.origBox!.x ?? 0) + dx)),
              y: Math.max(0, Math.min(1 - b.h, (this.dragStart!.origBox!.y ?? 0) + dy)),
            }
          : b,
      );
      this.boxes.set(arr);
      this.refreshRender();
      return;
    }

    if (this.dragMode === 'resize-br' && this.dragStart.origBox) {
      const arr = this.boxes().map((b) =>
        b.id === this.selectedBoxId()
          ? {
              ...b,
              w: Math.max(0.01, Math.min(1 - b.x, nx - b.x)),
              h: Math.max(0.01, Math.min(1 - b.y, ny - b.y)),
            }
          : b,
      );
      this.boxes.set(arr);
      this.refreshRender();
    }
  }

  onPointerUp(): void {
    if (this.dragMode === 'create' && this.drawingNew) {
      // Discard tiny boxes
      if (this.drawingNew.w >= 0.005 && this.drawingNew.h >= 0.005) {
        const arr = [...this.boxes()];
        if (!arr.find((b) => b.id === this.drawingNew!.id)) arr.push(this.drawingNew);
        this.boxes.set(arr);
        this.selectedBoxId.set(this.drawingNew.id);
      } else {
        this.boxes.set(this.boxes().filter((b) => b.id !== this.drawingNew!.id));
      }
    }
    this.dragMode = null;
    this.dragStart = null;
    this.drawingNew = null;
    this.refreshRender();
  }

  private refreshRender(): void {
    const c = this.canvasRef()?.nativeElement;
    if (!c) return;
    // Re-grab image from canvas — we reload from src to avoid keeping a ref
    const img = this.currentImage();
    if (!img) return;
    const el = new Image();
    el.onload = () => this.renderAll(el);
    el.src = this.imageSrc();
  }

  deleteSelected(): void {
    if (this.selectedBoxId() == null) return;
    this.boxes.set(this.boxes().filter((b) => b.id !== this.selectedBoxId()));
    this.selectedBoxId.set(null);
    this.refreshRender();
  }

  addClass(): void {
    const name = this.newClassName().trim();
    if (!name) return;
    const existing = this.classes();
    if (existing.some((c) => c.name.toLowerCase() === name.toLowerCase())) return;
    const id = Math.max(-1, ...existing.map((c) => c.id)) + 1;
    const next = [...existing, { id, name }];
    this.studio.updateDatasetClasses(
      this.datasetId(),
      next.map((c) => c.name),
    ).subscribe({
      next: (payload) => {
        const names = payload.names ?? next.map((c) => c.name);
        this.classes.set(names.map((className, index) => ({ id: index, name: className })));
        this.currentClass.set(Math.max(0, names.length - 1));
        this.newClassName.set('');
      },
      error: (err: { error?: { detail?: string } }) => {
        this.toastr.error(err?.error?.detail ?? this.translate.instant('TOAST.ERROR'));
      },
    });
  }

  prev(): void {
    if (this.imageIndex() <= 0) return;
    const dsId = this.datasetId();
    this.router.navigate(['/app/ai-studio/datasets', dsId, 'annotate', this.imageIndex() - 1]);
  }

  next(): void {
    if (this.imageIndex() >= this.imageCount() - 1) return;
    const dsId = this.datasetId();
    this.router.navigate(['/app/ai-studio/datasets', dsId, 'annotate', this.imageIndex() + 1]);
  }

  save(): void {
    const img = this.currentImage();
    if (!img) return;
    this.saving.set(true);
    const payload = {
      annotations: this.boxes().map<BBoxAnnotation>((b) => ({
        class_id: b.classId,
        class_name: b.className,
        bbox: [b.x, b.y, b.w, b.h],
      })),
      width: this.naturalW() || null,
      height: this.naturalH() || null,
    };
    this.studio.updateAnnotations(img.id, payload).subscribe({
      next: () => {
        this.saving.set(false);
        this.toastr.success(this.translate.instant('TOAST.SUCCESS'));
      },
      error: (err) => {
        this.saving.set(false);
        this.toastr.error(err?.error?.detail ?? this.translate.instant('TOAST.ERROR'));
      },
    });
  }
}
