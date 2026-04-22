import { Component, inject, OnInit, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { MatTableModule } from '@angular/material/table';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatTooltipModule } from '@angular/material/tooltip';
import { MatDialog } from '@angular/material/dialog';
import { APP_DIALOG_DEFAULTS } from '../../../core/dialog/app-dialog-defaults';
import { DatePipe } from '@angular/common';
import { ToastrService } from 'ngx-toastr';
import { AIStudioService } from '../../../core/services/ai-studio.service';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { DatasetResponse } from '../../../core/models';
import { DatasetCreateDialogComponent } from './dataset-create-dialog.component';
import { DatasetUploadDialogComponent } from './dataset-upload-dialog.component';
import { DatasetZipUploadDialogComponent } from './dataset-zip-upload-dialog.component';

@Component({
  selector: 'app-dataset-list',
  standalone: true,
  imports: [
    RouterLink,
    TranslateModule,
    MatTableModule,
    MatButtonModule,
    MatIconModule,
    MatTooltipModule,
    DatePipe,
  ],
  templateUrl: './dataset-list.component.html',
})
export class DatasetListComponent implements OnInit {
  private studioService = inject(AIStudioService);
  private dialog = inject(MatDialog);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);

  datasets = signal<DatasetResponse[]>([]);
  displayedColumns = ['name', 'category', 'image_count', 'status', 'created_at', 'actions'];

  ngOnInit(): void { this.loadDatasets(); }

  loadDatasets(): void {
    this.studioService.listDatasets().subscribe({
      next: (data) => this.datasets.set(data),
      error: (err) => this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR'), this.translate.instant('TOAST.ERROR')),
    });
  }

  openCreateDialog(): void {
    this.dialog.open(DatasetCreateDialogComponent, { ...APP_DIALOG_DEFAULTS })
      .afterClosed().subscribe((result) => { if (result) this.loadDatasets(); });
  }

  openUploadDialog(dataset: DatasetResponse): void {
    this.dialog.open(DatasetUploadDialogComponent, { ...APP_DIALOG_DEFAULTS, data: dataset })
      .afterClosed().subscribe((result) => { if (result) this.loadDatasets(); });
  }

  openZipUploadDialog(dataset: DatasetResponse): void {
    this.dialog.open(DatasetZipUploadDialogComponent, { ...APP_DIALOG_DEFAULTS, data: dataset })
      .afterClosed().subscribe((result) => { if (result) this.loadDatasets(); });
  }

  deleteDataset(id: string): void {
    if (!confirm('Are you sure you want to delete this dataset?')) return;
    this.studioService.deleteDataset(id).subscribe({
      next: () => { this.toastr.success(this.translate.instant('TOAST.DATASET_DELETED'), this.translate.instant('TOAST.SUCCESS')); this.loadDatasets(); },
      error: (err) => this.toastr.error(err.error?.detail || this.translate.instant('TOAST.DATASET_DELETE_FAIL'), this.translate.instant('TOAST.ERROR')),
    });
  }
}
