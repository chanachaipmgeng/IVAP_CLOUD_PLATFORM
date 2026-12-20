import { Component, inject, OnInit, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { forkJoin } from 'rxjs';
import { MAT_DIALOG_DATA, MatDialogRef, MatDialogModule } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { MatButtonModule } from '@angular/material/button';
import { MatExpansionModule } from '@angular/material/expansion';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { ToastrService } from 'ngx-toastr';
import { AIStudioService } from '@app/core/services/ai-studio.service';
import { DatasetResponse, DatasetVersionResponse } from '@app/core/models';
import { IvapFormFieldDirective } from '@app/shared/components/ivap-form-field/ivap-form-field.directive';

export interface TrainingCreateDialogData {
  datasetId?: string;
}

@Component({
  selector: 'app-training-create-dialog',
  standalone: true,
  host: { class: 'ivap-m3-native block' },
  imports: [
    ReactiveFormsModule,
    MatDialogModule,
    MatFormFieldModule,
    MatInputModule,
    MatSelectModule,
    MatButtonModule,
    MatExpansionModule,
    TranslateModule,
    IvapFormFieldDirective,
  ],
  template: `
    <h2 mat-dialog-title style="color: var(--text-primary);">{{ 'AI_STUDIO.TRAIN_DIALOG_TITLE' | translate }}</h2>
    <mat-dialog-content class="!min-w-[min(100vw-2rem,520px)]">
      <form [formGroup]="form" class="flex flex-col gap-4 mt-2">
        <mat-form-field ivapField="form" subscriptSizing="dynamic" appearance="outline">
          <mat-label>{{ 'AI_STUDIO.TRAIN_DATASET' | translate }}</mat-label>
          <mat-select formControlName="dataset_id">
            @for (ds of datasets(); track ds.id) {
              <mat-option [value]="ds.id">{{ ds.name }} ({{ 'AI_STUDIO.TRAIN_IMG_COUNT' | translate: { count: ds.image_count } }})</mat-option>
            }
          </mat-select>
        </mat-form-field>
        <mat-form-field ivapField="form" subscriptSizing="dynamic" appearance="outline">
          <mat-label>{{ 'AI_STUDIO.TRAIN_VERSION' | translate }}</mat-label>
          <mat-select formControlName="dataset_version_id">
            @for (v of versions(); track v.id) {
              <mat-option [value]="v.id">{{ v.version_label }} ({{ v.image_count }})</mat-option>
            }
          </mat-select>
        </mat-form-field>
        <mat-form-field ivapField="form" subscriptSizing="dynamic" appearance="outline">
          <mat-label>{{ 'AI_STUDIO.TRAIN_CLASSES' | translate }}</mat-label>
          <input matInput formControlName="classes" />
          <mat-hint>{{ 'AI_STUDIO.TRAIN_CLASSES_HINT' | translate }}</mat-hint>
        </mat-form-field>
        <mat-form-field ivapField="form" subscriptSizing="dynamic" appearance="outline">
          <mat-label>{{ 'AI_STUDIO.TRAIN_BASE' | translate }}</mat-label>
          <mat-select formControlName="base_model">
            <mat-option value="yolov8n.pt">{{ 'AI_STUDIO.TRAIN_YOLO_N' | translate }}</mat-option>
            <mat-option value="yolov8s.pt">{{ 'AI_STUDIO.TRAIN_YOLO_S' | translate }}</mat-option>
            <mat-option value="yolov8m.pt">{{ 'AI_STUDIO.TRAIN_YOLO_M' | translate }}</mat-option>
            <mat-option value="yolov8l.pt">{{ 'AI_STUDIO.TRAIN_YOLO_L' | translate }}</mat-option>
          </mat-select>
        </mat-form-field>
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-x-3">
          <mat-form-field ivapField="form" subscriptSizing="dynamic" appearance="outline">
            <mat-label>{{ 'AI_STUDIO.TRAIN_EPOCHS' | translate }}</mat-label>
            <input matInput type="number" formControlName="epochs" />
          </mat-form-field>
          <mat-form-field ivapField="form" subscriptSizing="dynamic" appearance="outline">
            <mat-label>{{ 'AI_STUDIO.TRAIN_BATCH' | translate }}</mat-label>
            <input matInput type="number" formControlName="batch_size" />
          </mat-form-field>
          <mat-form-field ivapField="form" subscriptSizing="dynamic" appearance="outline">
            <mat-label>{{ 'AI_STUDIO.TRAIN_IMGSZ' | translate }}</mat-label>
            <input matInput type="number" formControlName="imgsz" />
          </mat-form-field>
          <mat-form-field ivapField="form" subscriptSizing="dynamic" appearance="outline">
            <mat-label>{{ 'AI_STUDIO.TRAIN_WORKERS' | translate }}</mat-label>
            <input matInput type="number" formControlName="workers" />
          </mat-form-field>
          <mat-form-field ivapField="form" subscriptSizing="dynamic" appearance="outline">
            <mat-label>{{ 'AI_STUDIO.TRAIN_PATIENCE' | translate }}</mat-label>
            <input matInput type="number" formControlName="patience" />
          </mat-form-field>
          <mat-form-field ivapField="form" subscriptSizing="dynamic" appearance="outline">
            <mat-label>{{ 'AI_STUDIO.TRAIN_DEVICE' | translate }}</mat-label>
            <input matInput type="text" formControlName="device" [placeholder]="'AI_STUDIO.TRAIN_DEVICE_HINT' | translate" />
          </mat-form-field>
        </div>

        <mat-expansion-panel class="!shadow-none !rounded-xl" style="border: 1px solid var(--border-color);">
          <mat-expansion-panel-header>
            <mat-panel-title style="color: var(--text-primary);">
              {{ 'AI_STUDIO.TRAIN_SECTION_ADVANCED' | translate }}
            </mat-panel-title>
          </mat-expansion-panel-header>
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-x-3 pb-2">
            <mat-form-field ivapField="form" subscriptSizing="dynamic" appearance="outline">
              <mat-label>{{ 'AI_STUDIO.TRAIN_LR0' | translate }}</mat-label>
              <input matInput type="number" step="0.0001" formControlName="lr0" />
              <mat-hint>{{ 'AI_STUDIO.TRAIN_LR0_HINT' | translate }}</mat-hint>
            </mat-form-field>
            <mat-form-field ivapField="form" subscriptSizing="dynamic" appearance="outline">
              <mat-label>{{ 'AI_STUDIO.TRAIN_OPTIMIZER' | translate }}</mat-label>
              <mat-select formControlName="optimizer">
                <mat-option value="">{{ 'AI_STUDIO.TRAIN_OPTION_DEFAULT' | translate }}</mat-option>
                <mat-option value="auto">auto</mat-option>
                <mat-option value="SGD">SGD</mat-option>
                <mat-option value="Adam">Adam</mat-option>
                <mat-option value="AdamW">AdamW</mat-option>
              </mat-select>
            </mat-form-field>
            <mat-form-field ivapField="form" subscriptSizing="dynamic" appearance="outline">
              <mat-label>{{ 'AI_STUDIO.TRAIN_WARMUP' | translate }}</mat-label>
              <input matInput type="number" step="0.1" formControlName="warmup_epochs" />
            </mat-form-field>
            <mat-form-field ivapField="form" subscriptSizing="dynamic" appearance="outline">
              <mat-label>{{ 'AI_STUDIO.TRAIN_SEED' | translate }}</mat-label>
              <input matInput type="number" formControlName="seed" />
            </mat-form-field>
            <mat-form-field ivapField="form" subscriptSizing="dynamic" appearance="outline">
              <mat-label>{{ 'AI_STUDIO.TRAIN_AMP' | translate }}</mat-label>
              <mat-select formControlName="amp">
                <mat-option value="">{{ 'AI_STUDIO.TRAIN_OPTION_DEFAULT' | translate }}</mat-option>
                <mat-option value="true">{{ 'AI_STUDIO.TRAIN_BOOL_YES' | translate }}</mat-option>
                <mat-option value="false">{{ 'AI_STUDIO.TRAIN_BOOL_NO' | translate }}</mat-option>
              </mat-select>
            </mat-form-field>
            <mat-form-field ivapField="form" subscriptSizing="dynamic" appearance="outline">
              <mat-label>{{ 'AI_STUDIO.TRAIN_COS_LR' | translate }}</mat-label>
              <mat-select formControlName="cos_lr">
                <mat-option value="">{{ 'AI_STUDIO.TRAIN_OPTION_DEFAULT' | translate }}</mat-option>
                <mat-option value="true">{{ 'AI_STUDIO.TRAIN_BOOL_YES' | translate }}</mat-option>
                <mat-option value="false">{{ 'AI_STUDIO.TRAIN_BOOL_NO' | translate }}</mat-option>
              </mat-select>
            </mat-form-field>
            <mat-form-field ivapField="form" subscriptSizing="dynamic" appearance="outline" class="sm:col-span-2">
              <mat-label>{{ 'AI_STUDIO.TRAIN_CACHE' | translate }}</mat-label>
              <mat-select formControlName="cache">
                <mat-option value="">{{ 'AI_STUDIO.TRAIN_OPTION_DEFAULT' | translate }}</mat-option>
                <mat-option value="false">{{ 'AI_STUDIO.TRAIN_CACHE_OFF' | translate }}</mat-option>
                <mat-option value="disk">{{ 'AI_STUDIO.TRAIN_CACHE_DISK' | translate }}</mat-option>
                <mat-option value="ram">{{ 'AI_STUDIO.TRAIN_CACHE_RAM' | translate }}</mat-option>
              </mat-select>
            </mat-form-field>
          </div>
        </mat-expansion-panel>
      </form>
    </mat-dialog-content>
    <mat-dialog-actions align="end">
      <button mat-stroked-button mat-dialog-close style="color: var(--text-muted);">{{ 'COMMON.CANCEL' | translate }}</button>
      <button mat-flat-button color="primary" [disabled]="saving() || form.invalid" (click)="save()">
        {{ saving() ? ('AI_STUDIO.TRAIN_STARTING' | translate) : ('AI_STUDIO.TRAIN_START' | translate) }}
      </button>
    </mat-dialog-actions>
  `,
})
export class TrainingCreateDialogComponent implements OnInit {
  private fb = inject(FormBuilder);
  private studioService = inject(AIStudioService);
  private dialogRef = inject(MatDialogRef<TrainingCreateDialogComponent>);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);
  private dialogData = inject<TrainingCreateDialogData | null>(MAT_DIALOG_DATA, {
    optional: true,
  });

  datasets = signal<DatasetResponse[]>([]);
  versions = signal<DatasetVersionResponse[]>([]);
  saving = signal(false);
  private loadedClasses = '';

  form = this.fb.group({
    dataset_id: ['', Validators.required],
    dataset_version_id: [''],
    classes: [''],
    base_model: ['yolov8n.pt'],
    epochs: [50, [Validators.required, Validators.min(1)]],
    batch_size: [16, [Validators.required, Validators.min(1)]],
    imgsz: [640, [Validators.required, Validators.min(32), Validators.max(1280)]],
    workers: [''],
    patience: [''],
    device: [''],
    lr0: [''],
    optimizer: [''],
    warmup_epochs: [''],
    seed: [''],
    amp: [''],
    cos_lr: [''],
    cache: [''],
  });

  ngOnInit(): void {
    const preset = this.dialogData?.datasetId;
    if (preset) {
      this.form.patchValue({ dataset_id: preset });
    }
    this.studioService.listDatasets().subscribe({
      next: (data) => {
        this.datasets.set(data);
        const selected = String(this.form.controls.dataset_id.value ?? '');
        if (selected) this.loadDatasetMeta(selected);
      },
    });
    this.form.controls.dataset_id.valueChanges.subscribe((id) => {
      const datasetId = String(id ?? '');
      if (datasetId) this.loadDatasetMeta(datasetId);
    });
  }

  private loadDatasetMeta(datasetId: string): void {
    forkJoin({
      versions: this.studioService.listDatasetVersions(datasetId),
      classes: this.studioService.getDatasetClasses(datasetId),
    }).subscribe({
      next: ({ versions, classes }) => {
        this.versions.set(versions ?? []);
        const latest = versions?.[0]?.id ?? '';
        const names = (classes.names ?? []).join(', ');
        this.loadedClasses = names;
        this.form.patchValue(
          { dataset_version_id: latest, classes: names },
          { emitEvent: false },
        );
      },
    });
  }

  private parseClasses(raw: string | null | undefined): string[] {
    return String(raw ?? '')
      .split(',')
      .map((name) => name.trim())
      .filter((name) => name.length > 0);
  }

  save(): void {
    this.saving.set(true);
    const val = this.form.getRawValue();
    const config: Record<string, string | number | boolean | string[]> = {
      epochs: Number(val.epochs),
      batch_size: Number(val.batch_size),
      imgsz: Number(val.imgsz),
    };
    this.appendOptionalInt(config, 'workers', val.workers);
    this.appendOptionalInt(config, 'patience', val.patience);
    this.appendOptionalFloat(config, 'lr0', val.lr0);
    this.appendOptionalInt(config, 'warmup_epochs', val.warmup_epochs);
    this.appendOptionalInt(config, 'seed', val.seed);
    const dev = String(val.device ?? '').trim();
    if (dev) {
      config['device'] = dev;
    }
    const optimizer = String(val.optimizer ?? '').trim();
    if (optimizer) {
      config['optimizer'] = optimizer;
    }
    this.appendOptionalBool(config, 'amp', val.amp);
    this.appendOptionalBool(config, 'cos_lr', val.cos_lr);
    const cache = String(val.cache ?? '').trim();
    if (cache === 'false') {
      config['cache'] = false;
    } else if (cache === 'disk' || cache === 'ram') {
      config['cache'] = cache;
    }
    const datasetId = val.dataset_id as string;
    const names = this.parseClasses(val.classes);
    const classesChanged = names.join(', ') !== this.loadedClasses;
    const selectedVersion = String(val.dataset_version_id ?? '').trim();
    const fail = (err: { error?: { detail?: string } }) => {
      this.saving.set(false);
      this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR'), this.translate.instant('TOAST.ERROR'));
    };
    const start = (versionId: string | null) => {
      if (names.length) {
        config['classes'] = names;
      }
      this.studioService.createTrainingJob({
        dataset_id: datasetId,
        dataset_version_id: versionId,
        base_model: val.base_model as string,
        config,
      }).subscribe({
        next: () => {
          this.toastr.success(this.translate.instant('TOAST.TRAINING_STARTED'), this.translate.instant('TOAST.SUCCESS'));
          this.dialogRef.close(true);
        },
        error: fail,
      });
    };
    const afterClasses = () => {
      if (classesChanged || !selectedVersion) {
        this.studioService.createDatasetVersion(datasetId).subscribe({
          next: (version) => start(version.id),
          error: fail,
        });
        return;
      }
      start(selectedVersion);
    };
    if (names.length) {
      this.studioService.updateDatasetClasses(datasetId, names).subscribe({
        next: afterClasses,
        error: fail,
      });
      return;
    }
    afterClasses();
  }

  private appendOptionalInt(
    config: Record<string, string | number | boolean | string[]>,
    key: string,
    raw: string | number | null | undefined,
  ): void {
    const text = String(raw ?? '').trim();
    if (text === '') return;
    const n = parseInt(text, 10);
    if (!Number.isNaN(n) && n >= 0) {
      config[key] = n;
    }
  }

  private appendOptionalFloat(
    config: Record<string, string | number | boolean | string[]>,
    key: string,
    raw: string | number | null | undefined,
  ): void {
    const text = String(raw ?? '').trim();
    if (text === '') return;
    const n = parseFloat(text);
    if (!Number.isNaN(n) && n > 0) {
      config[key] = n;
    }
  }

  private appendOptionalBool(
    config: Record<string, string | number | boolean | string[]>,
    key: string,
    raw: string | null | undefined,
  ): void {
    const text = String(raw ?? '').trim();
    if (text === 'true') {
      config[key] = true;
    } else if (text === 'false') {
      config[key] = false;
    }
  }
}
