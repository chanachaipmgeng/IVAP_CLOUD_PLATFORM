import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { DatePipe } from '@angular/common';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatDialogRef, MAT_DIALOG_DATA, MatDialogModule } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { MatButtonModule } from '@angular/material/button';
import { MatSlideToggleModule } from '@angular/material/slide-toggle';
import { MatCheckboxModule } from '@angular/material/checkbox';
import { MatIconModule } from '@angular/material/icon';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { MatTooltipModule } from '@angular/material/tooltip';
import { ToastrService } from 'ngx-toastr';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { AIModelService } from '@app/core/services/ai-model.service';
import { AlgorithmService } from '@app/core/services/algorithm.service';
import { CompanyService } from '@app/core/services/company.service';
import { TokenService } from '@app/core/services/token.service';
import {
  AIModelResponse,
  AIModelStatsResponse,
  AIModelVersionsResponse,
  AlgorithmDefinition,
  CompanyResponse,
} from '@app/core/models';
import { algorithmTypeMatchesModelType } from '@app/core/utils/algorithm-model-match';
import { FileDropZoneDirective } from '@app/shared/directives/file-drop-zone.directive';
import { IvapFormFieldDirective } from '@app/shared/components/ivap-form-field/ivap-form-field.directive';

/** ส่งจาก Global Models (superadmin) หรือหน้าโมเดลของ tenant */
export interface AIModelDialogPayload {
  model: AIModelResponse;
  mode: 'superadmin' | 'tenant';
  /** เมื่อ superadmin เปิด tenant พร้อม ``?company_id=`` */
  apiCompanyId?: string | null;
}

export type AIModelDialogInput = AIModelResponse | AIModelDialogPayload | null;

@Component({
  selector: 'app-ai-model-dialog',
  standalone: true,
  host: { class: 'ivap-m3-native block' },
  imports: [
    DatePipe,
    ReactiveFormsModule,
    MatDialogModule,
    MatFormFieldModule,
    MatInputModule,
    MatSelectModule,
    MatButtonModule,
    MatSlideToggleModule,
    MatCheckboxModule,
    MatProgressSpinnerModule,
    MatIconModule,
    MatTooltipModule,
    TranslateModule,
    FileDropZoneDirective,
    IvapFormFieldDirective,
  ],
  template: `
    <h2 mat-dialog-title>
      {{ dialogCtx().isCreate ? ('AI_MODEL_DIALOG.CREATE_TITLE' | translate) : ('AI_MODEL_DIALOG.EDIT_TITLE' | translate) }}
    </h2>
    <mat-dialog-content>
      <form [formGroup]="form" class="flex flex-col gap-1 mt-2">
        <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic">
          <mat-label>Model Name</mat-label>
          <input matInput formControlName="name" />
        </mat-form-field>
        @if (dialogCtx().isCreate) {
          <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic">
            <mat-label>Model Type</mat-label>
            <mat-select formControlName="model_type">
              <mat-option value="yolov8">YOLOv8</mat-option>
              <mat-option value="insightface">InsightFace</mat-option>
              <mat-option value="custom">Custom</mat-option>
            </mat-select>
          </mat-form-field>
          <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic" class="w-full">
            <mat-label>Assign to</mat-label>
            <mat-select formControlName="assign_company_id">
              <mat-option [value]="''">All companies (replicate to each tenant)</mat-option>
              @for (c of companies(); track c.id) {
                <mat-option [value]="c.id">{{ c.name }}</mat-option>
              }
            </mat-select>
            <mat-hint>Leave “All” to add one model row for every company.</mat-hint>
          </mat-form-field>
        }
        <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic">
          <mat-label>File Path</mat-label>
          <input
            matInput
            formControlName="file_path"
            placeholder="/app/models_store/fall_detection.pt"
          />
        </mat-form-field>
        @if (dialogCtx().isCreate) {
          <p class="text-xs m-0 -mt-2" style="color: var(--text-secondary);">
            {{ 'SUPERADMIN_MODEL.DOCKER_MOUNT_NOTE_1' | translate }}<br>
            {{ 'SUPERADMIN_MODEL.DOCKER_MOUNT_NOTE_2' | translate }}
          </p>
        }
        <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic">
          <mat-label>Version</mat-label>
          <input matInput formControlName="version" placeholder="1.0.0" />
        </mat-form-field>
        <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic" class="w-full">
          <mat-label>{{ 'AI_MODEL_DIALOG.FIELD_ALGORITHM_CODE' | translate }}</mat-label>
          <mat-select formControlName="algorithm_code">
            <mat-option value="">{{ 'AI_MODEL_DIALOG.ALGORITHM_NONE' | translate }}</mat-option>
            @for (a of filteredAlgorithms(); track a.code) {
              <mat-option [value]="a.code">{{ a.name }} ({{ a.code }})</mat-option>
            }
          </mat-select>
          <mat-hint>{{ 'AI_MODEL_DIALOG.ALGORITHM_HINT' | translate }}</mat-hint>
        </mat-form-field>
        <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic" class="w-full">
          <mat-label>{{ 'AI_MODEL_DIALOG.FIELD_CONFIG_JSON' | translate }}</mat-label>
          <textarea matInput formControlName="config_json" rows="6" class="font-mono text-xs"></textarea>
          <mat-hint>{{ 'AI_MODEL_DIALOG.CONFIG_JSON_HINT' | translate }}</mat-hint>
        </mat-form-field>
        @if (!dialogCtx().isCreate) {
          <mat-slide-toggle formControlName="is_active" color="primary">{{ 'COMMON.ACTIVE' | translate }}</mat-slide-toggle>
        }
      </form>
      @if (!dialogCtx().isCreate) {
        <div class="mt-4 pt-4 border-t space-y-3" style="border-color: var(--mat-sys-outline-variant);">
          <h3 class="text-xs font-semibold uppercase tracking-wider m-0" style="color: var(--text-muted);">
            {{ 'SUPERADMIN_MODEL.WEIGHT_VERSIONS' | translate }}
          </h3>
          <p class="text-[11px] m-0 leading-relaxed" style="color: var(--text-secondary);">
            {{ 'SUPERADMIN_MODEL.UPLOAD_HINT' | translate }}
          </p>
          <div
            class="file-drop-zone flex flex-wrap gap-2 items-center p-3 rounded-lg border-2 border-dashed"
            style="border-color: var(--border-color);"
            appFileDropZone
            [accept]="weightAccept"
            (filesDropped)="onWeightFilesDropped($event)"
            role="button" tabindex="0" (click)="weightFile.click()" (keyup.enter)="weightFile.click()"
          >
            <input
              #weightFile
              type="file"
              class="hidden"
              [accept]="weightAccept"
              (change)="onWeightFileChange($event)"
            />
            <button mat-stroked-button type="button" (click)="weightFile.click(); $event.stopPropagation()">
              <mat-icon class="!text-lg">upload</mat-icon>
              {{ 'SUPERADMIN_MODEL.UPLOAD_WEIGHT' | translate }}
            </button>
            <span class="text-[11px] w-full m-0" style="color: var(--text-muted);">{{ 'COMMON.FILE_DROP_OR_CLICK' | translate }}</span>
            @if (stagedWeight(); as sw) {
              <span
                class="text-[11px] font-mono inline-flex items-center gap-1 px-2 py-1 rounded"
                style="background: rgba(245, 158, 11, 0.12); color: #f59e0b;"
                [matTooltip]="'SUPERADMIN_MODEL.STAGED_HINT' | translate"
              >
                <mat-icon class="!text-[14px] !w-3.5 !h-3.5">schedule</mat-icon>
                {{ sw.name }} ({{ formatFileSize(sw.size) }})
              </span>
              <button
                mat-button
                type="button"
                class="!text-[11px] !min-h-7"
                (click)="clearStagedWeight()"
              >
                {{ 'COMMON.CANCEL' | translate }}
              </button>
            }
          </div>
          @if (versionsLoading()) {
            <mat-spinner diameter="28" />
          } @else if (versions()) {
            <ul class="list-none m-0 p-0 space-y-2 max-h-56 overflow-y-auto layout-scrollbar">
              @for (entry of versionEntriesForUi(); track entry.path) {
                <li
                  class="rounded-lg px-3 py-2 border flex flex-col gap-1"
                  [style.background]="entry.isCurrent ? 'rgba(6, 182, 212, 0.08)' : 'var(--surface-muted)'"
                  [style.border-color]="entry.isCurrent ? 'rgba(6, 182, 212, 0.3)' : 'rgba(55, 65, 81, 0.5)'"
                >
                  <div class="flex items-center gap-2">
                    <code class="text-[11px] break-all flex-1" style="color: var(--text-primary);">{{ entry.path }}</code>
                    @if (entry.fileExists) {
                      <span class="text-[9px] uppercase tracking-wide px-1.5 py-0.5 rounded"
                            style="background: rgba(34, 197, 94, 0.15); color: #22c55e;">ON DISK</span>
                    } @else {
                      <span class="text-[9px] uppercase tracking-wide px-1.5 py-0.5 rounded"
                            style="background: rgba(239, 68, 68, 0.15); color: #ef4444;">MISSING</span>
                    }
                  </div>
                  <div class="flex items-center gap-2 flex-wrap">
                    @if (entry.isCurrent) {
                      <span class="text-[10px] uppercase tracking-wide font-semibold" style="color: var(--accent-cyan);">{{ 'SUPERADMIN_MODEL.CURRENT_VERSION' | translate }}</span>
                    } @else {
                      <button
                        mat-stroked-button
                        type="button"
                        class="!text-xs !min-h-7"
                        [disabled]="saving() || !entry.fileExists"
                        (click)="rollbackToVersion(entry.path)"
                      >
                        <mat-icon class="!text-sm !w-4 !h-4">restore</mat-icon>
                        {{ 'SUPERADMIN_MODEL.ROLLBACK' | translate }}
                      </button>
                    }
                    @if (entry.changedAt) {
                      <span class="text-[10px]" style="color: var(--text-muted);">{{ entry.changedAt | date:'short' }}</span>
                    }
                    @if (entry.label) {
                      <span class="text-[10px] italic" style="color: var(--text-secondary);">{{ entry.label }}</span>
                    }
                  </div>
                  @if (entry.sizeBytes != null || entry.sha256) {
                    <div class="flex items-center gap-3 flex-wrap text-[10px] font-mono" style="color: var(--text-muted);">
                      @if (entry.sizeBytes != null) {
                        <span class="inline-flex items-center gap-1">
                          <mat-icon class="!text-[12px] !w-3 !h-3">save</mat-icon>
                          {{ formatFileSize(entry.sizeBytes) }}
                        </span>
                      }
                      @if (entry.sha256) {
                        <span class="inline-flex items-center gap-1" [matTooltip]="entry.sha256">
                          <mat-icon class="!text-[12px] !w-3 !h-3">fingerprint</mat-icon>
                          sha256:{{ shortSha(entry.sha256) }}
                        </span>
                      }
                    </div>
                  }
                </li>
              }
            </ul>
            <div class="flex items-center gap-2 mt-2">
              <mat-checkbox
                [checked]="restartPipelinesOnRollback()"
                (change)="restartPipelinesOnRollback.set($event.checked)"
                color="primary"
              >
                <span class="text-[11px]" style="color: var(--text-secondary);">
                  {{ 'SUPERADMIN_MODEL.RESTART_PIPELINES' | translate }}
                </span>
              </mat-checkbox>
            </div>
          }
        </div>
        <div class="mt-4 pt-4 border-t space-y-3" style="border-color: var(--mat-sys-outline-variant);">
          <h3 class="text-xs font-semibold uppercase tracking-wider m-0" style="color: var(--text-muted);">
            Usage stats (30 days)
          </h3>
          @if (statsLoading()) {
            <mat-spinner diameter="28" />
          } @else if (stats()) {
            <p class="text-sm m-0" style="color: var(--text-primary);">
              <strong>{{ stats()!.total_events }}</strong> events
              @if (stats()!.avg_confidence != null) {
                <span class="opacity-80"> · avg confidence {{ (stats()!.avg_confidence! * 100).toFixed(0) }}%</span>
              }
            </p>
            @if (stats()!.top_event_types.length) {
              <div class="text-xs space-y-1" style="color: var(--text-secondary);">
                <p class="m-0 font-medium" style="color: var(--text-muted);">Top event types</p>
                <ul class="m-0 pl-4 list-disc">
                  @for (t of stats()!.top_event_types; track t.event_type) {
                    <li>{{ t.event_type }} — {{ t.count }}</li>
                  }
                </ul>
              </div>
            }
          }
        </div>
      }
    </mat-dialog-content>
    <mat-dialog-actions align="end">
      <button mat-stroked-button mat-dialog-close>{{ 'COMMON.CANCEL' | translate }}</button>
      <button mat-flat-button color="primary" [disabled]="saving() || form.invalid" (click)="save()">
        {{ saving() ? ('COMMON.LOADING' | translate) : ('COMMON.SAVE' | translate) }}
      </button>
    </mat-dialog-actions>
  `,
})
export class AIModelDialogComponent implements OnInit {
  private fb = inject(FormBuilder);
  private aiModelService = inject(AIModelService);
  private algorithmService = inject(AlgorithmService);
  private companyService = inject(CompanyService);
  private tokenService = inject(TokenService);
  private dialogRef = inject(MatDialogRef<AIModelDialogComponent>);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);

  readonly rawDialogData = inject<AIModelDialogInput>(MAT_DIALOG_DATA, { optional: true }) ?? null;

  readonly dialogCtx = computed(() => {
    const d = this.rawDialogData;
    if (d == null) {
      return {
        isCreate: true,
        tenantApi: false,
        model: null as AIModelResponse | null,
        apiCompanyId: null as string | null,
      };
    }
    if (typeof d === 'object' && d !== null && 'mode' in d && 'model' in d) {
      const p = d as AIModelDialogPayload;
      return {
        isCreate: false,
        tenantApi: p.mode === 'tenant',
        model: p.model,
        apiCompanyId: p.apiCompanyId ?? null,
      };
    }
    const m = d as AIModelResponse;
    return {
      isCreate: false,
      tenantApi: false,
      model: m,
      apiCompanyId: null as string | null,
    };
  });

  saving = signal(false);
  stats = signal<AIModelStatsResponse | null>(null);
  statsLoading = signal(false);
  companies = signal<CompanyResponse[]>([]);
  algorithms = signal<AlgorithmDefinition[]>([]);
  versions = signal<AIModelVersionsResponse | null>(null);
  versionsLoading = signal(false);

  readonly weightAccept = '.pt,.pth,.onnx,.engine';

  /** Phase 2.8 — A weight file selected but not yet uploaded (uploaded on Save). */
  stagedWeight = signal<File | null>(null);

  restartPipelinesOnRollback = signal(false);

  filteredAlgorithms = computed(() => {
    const ctx = this.dialogCtx();
    const modelType = ctx.isCreate
      ? this.form.controls.model_type.value
      : (ctx.model?.model_type ?? '');
    return this.algorithms().filter((a) => algorithmTypeMatchesModelType(a.model_type, modelType));
  });

  versionEntriesForUi = computed(() => {
    const v = this.versions();
    if (!v) return [];
    const cur = (v.current_file_path ?? '').trim();
    const out: {
      path: string;
      isCurrent: boolean;
      fileExists: boolean;
      changedAt: string | null;
      label: string | null;
      sizeBytes: number | null;
      sha256: string | null;
    }[] = [];

    // Current version first
    if (cur) {
      out.push({
        path: cur,
        isCurrent: true,
        fileExists: v.current_file_exists ?? false,
        changedAt: null,
        label: null,
        sizeBytes: v.current_file_size_bytes ?? null,
        sha256: v.current_file_sha256 ?? null,
      });
    }

    // Previous versions (newest first)
    const reversed = [...(v.versions ?? [])].reverse();
    for (const entry of reversed) {
      if (entry.path === cur) continue;
      if (out.some((o) => o.path === entry.path)) continue;
      out.push({
        path: entry.path,
        isCurrent: false,
        fileExists: entry.file_exists ?? false,
        changedAt: entry.changed_at ?? null,
        label: entry.label ?? null,
        sizeBytes: entry.file_size_bytes ?? null,
        sha256: entry.file_sha256 ?? null,
      });
    }
    return out;
  });

  /** Phase 2.8 — Human-readable file size (e.g. "47.2 MB"). */
  formatFileSize(bytes: number | null | undefined): string {
    if (bytes == null || !Number.isFinite(bytes) || bytes < 0) return '—';
    const units = ['B', 'KB', 'MB', 'GB', 'TB'];
    let v = bytes;
    let i = 0;
    while (v >= 1024 && i < units.length - 1) {
      v /= 1024;
      i++;
    }
    return `${v.toFixed(i === 0 ? 0 : 1)} ${units[i]}`;
  }

  /** Phase 2.8 — Truncate sha256 to a copyable preview ("abcdef…1234"). */
  shortSha(sha: string | null | undefined): string {
    if (!sha) return '';
    return sha.length > 14 ? `${sha.slice(0, 8)}…${sha.slice(-4)}` : sha;
  }

  form = this.fb.nonNullable.group({
    name: ['', Validators.required],
    model_type: ['yolov8', Validators.required],
    assign_company_id: ['' as string],
    file_path: [''],
    version: [''],
    algorithm_code: ['' as string],
    config_json: [''],
    is_active: [true],
  });

  private tenantOpts() {
    const ctx = this.dialogCtx();
    const cid =
      ctx.apiCompanyId?.trim() ||
      this.tokenService.getCompanyId() ||
      undefined;
    if (!ctx.tenantApi) return undefined;
    return { tenantApi: true as const, companyId: cid };
  }

  ngOnInit(): void {
    this.algorithmService.list({ is_active: true }).subscribe({
      next: (list) => this.algorithms.set(list),
      error: () => this.algorithms.set([]),
    });

    const ctx = this.dialogCtx();
    if (ctx.isCreate) {
      this.companyService.list({ limit: 500, is_active: true }).subscribe({
        next: (list) => this.companies.set(list),
        error: () => this.companies.set([]),
      });
      this.form.controls.model_type.valueChanges.subscribe(() => {
        const code = this.form.controls.algorithm_code.value;
        if (code && !this.filteredAlgorithms().some((a) => a.code === code)) {
          this.form.patchValue({ algorithm_code: '' });
        }
      });
      return;
    }
    const m = ctx.model!;
    this.form.patchValue({
      name: m.name,
      model_type: m.model_type,
      file_path: m.file_path ?? '',
      version: m.version ?? '',
      algorithm_code: m.algorithm_code ?? '',
      config_json: this.configToJson(m.config),
      is_active: m.is_active,
    });
    this.statsLoading.set(true);
    this.aiModelService.getStats(m.id, m.company_id, 30).subscribe({
      next: (s) => {
        this.stats.set(s);
        this.statsLoading.set(false);
      },
      error: () => {
        this.statsLoading.set(false);
      },
    });
    this.loadVersions();
  }

  loadVersions(): void {
    const m = this.dialogCtx().model;
    if (!m) return;
    this.versionsLoading.set(true);
    this.aiModelService.getVersions(m.id, this.tenantOpts()).subscribe({
      next: (v) => {
        this.versions.set(v);
        this.versionsLoading.set(false);
      },
      error: () => {
        this.versionsLoading.set(false);
      },
    });
  }

  /**
   * Phase 2.8 — Stage the chosen weight in memory rather than uploading
   * immediately. The actual upload happens inside ``save()`` so that
   * cancelling the dialog or aborting later never leaves orphan .pt files
   * sitting in the models directory.
   */
  onWeightFilesDropped(files: File[]): void {
    const file = files[0];
    if (file) this.stageWeightFile(file);
  }

  onWeightFileChange(ev: Event): void {
    const input = ev.target as HTMLInputElement;
    const file = input.files?.[0];
    input.value = '';
    if (file) this.stageWeightFile(file);
  }

  private stageWeightFile(file: File): void {
    this.stagedWeight.set(file);
    this.toastr.info(
      this.translate.instant('SUPERADMIN_MODEL.STAGED_TOAST', { name: file.name }),
      this.translate.instant('SUPERADMIN_MODEL.UPLOAD_WEIGHT'),
    );
  }

  clearStagedWeight(): void {
    this.stagedWeight.set(null);
  }

  private configToJson(config: Record<string, unknown> | null | undefined): string {
    if (!config || Object.keys(config).length === 0) return '';
    return JSON.stringify(config, null, 2);
  }

  private parseConfigJson(raw: string): Record<string, unknown> | null | 'invalid' {
    const t = raw.trim();
    if (!t) return null;
    try {
      const parsed = JSON.parse(t) as unknown;
      if (parsed === null || typeof parsed !== 'object' || Array.isArray(parsed)) {
        return 'invalid';
      }
      return parsed as Record<string, unknown>;
    } catch {
      return 'invalid';
    }
  }

  private modelMetadataPayload(val: ReturnType<typeof this.form.getRawValue>) {
    const config = this.parseConfigJson(val.config_json);
    const algorithm_code = val.algorithm_code?.trim() || null;
    return { config, algorithm_code };
  }

  /** Upload a staged weight (if any) and patch ``file_path`` before saving. */
  private async flushStagedWeight(): Promise<boolean> {
    const file = this.stagedWeight();
    if (!file) return true;
    try {
      const r = await this.aiModelService
        .uploadWeight(file, this.tenantOpts())
        .toPromise();
      if (r?.file_path) {
        this.form.patchValue({ file_path: r.file_path });
      }
      this.stagedWeight.set(null);
      return true;
    } catch (err: unknown) {
      const detail = (err as { error?: { detail?: string } })?.error?.detail;
      this.toastr.error(
        detail || this.translate.instant('TOAST.ERROR'),
        this.translate.instant('TOAST.ERROR'),
      );
      return false;
    }
  }

  rollbackToVersion(targetPath: string): void {
    const m = this.dialogCtx().model;
    if (!m) return;
    this.saving.set(true);
    this.aiModelService
      .rollback(
        m.id,
        {
          target_file_path: targetPath,
          restart_pipelines: this.restartPipelinesOnRollback(),
        },
        this.tenantOpts(),
      )
      .subscribe({
        next: (up) => {
          this.form.patchValue({ file_path: up.file_path ?? targetPath });
          this.saving.set(false);
          const msg = this.restartPipelinesOnRollback()
            ? this.translate.instant('SUPERADMIN_MODEL.ROLLBACK_WITH_RESTART')
            : this.translate.instant('TOAST.SUCCESS');
          this.toastr.success(msg, this.translate.instant('TOAST.SUCCESS'));
          this.loadVersions();
        },
        error: (err: { error?: { detail?: string } }) => {
          this.saving.set(false);
          this.toastr.error(
            err.error?.detail || this.translate.instant('TOAST.ERROR'),
            this.translate.instant('TOAST.ERROR'),
          );
        },
      });
  }

  async save(): Promise<void> {
    this.saving.set(true);
    // Phase 2.8 — upload any staged weight first so the file_path is fresh.
    const ok = await this.flushStagedWeight();
    if (!ok) {
      this.saving.set(false);
      return;
    }
    const val = this.form.getRawValue();
    const ctx = this.dialogCtx();
    const meta = this.modelMetadataPayload(val);
    if (meta.config === 'invalid') {
      this.saving.set(false);
      this.toastr.error(
        this.translate.instant('AI_MODEL_DIALOG.CONFIG_JSON_INVALID'),
        this.translate.instant('COMMON.ERROR'),
      );
      return;
    }

    if (!ctx.isCreate && ctx.model) {
      this.aiModelService
        .update(
          ctx.model.id,
          {
            name: val.name,
            file_path: val.file_path || undefined,
            version: val.version || undefined,
            algorithm_code: meta.algorithm_code,
            config: meta.config,
            is_active: val.is_active,
          },
          this.tenantOpts(),
        )
        .subscribe({
          next: () => {
            this.toastr.success(this.translate.instant('TOAST.SUCCESS'), this.translate.instant('TOAST.SUCCESS'));
            this.dialogRef.close(true);
          },
          error: (err: { error?: { detail?: string } }) => {
            this.saving.set(false);
            this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR'), this.translate.instant('TOAST.ERROR'));
          },
        });
      return;
    }

    this.aiModelService
      .create({
        name: val.name,
        model_type: val.model_type,
        file_path: val.file_path || undefined,
        version: val.version || undefined,
        algorithm_code: meta.algorithm_code,
        config: meta.config,
        company_id: val.assign_company_id?.trim() || undefined,
      })
      .subscribe({
        next: (rows) => {
          const n = rows.length;
          this.toastr.success(
            n > 1
              ? this.translate.instant('AI_MODEL_DIALOG.CREATED_MULTI', { count: n })
              : this.translate.instant('AI_MODEL_DIALOG.CREATED'),
            this.translate.instant('TOAST.SUCCESS'),
          );
          this.dialogRef.close(true);
        },
        error: (err: { error?: { detail?: string } }) => {
          this.saving.set(false);
          this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR'), this.translate.instant('TOAST.ERROR'));
        },
      });
  }
}
