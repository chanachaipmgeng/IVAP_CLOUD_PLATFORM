import { Component, inject, OnInit, signal } from '@angular/core';
import { MatTableModule } from '@angular/material/table';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatDialog } from '@angular/material/dialog';
import { DatePipe } from '@angular/common';
import { ToastrService } from 'ngx-toastr';
import { AIStudioService } from '../../../core/services/ai-studio.service';
import { DatasetResponse } from '../../../core/models';
import { DatasetCreateDialogComponent } from './dataset-create-dialog.component';
import { DatasetUploadDialogComponent } from './dataset-upload-dialog.component';

@Component({
  selector: 'app-dataset-list',
  standalone: true,
  imports: [MatTableModule, MatButtonModule, MatIconModule, DatePipe],
  templateUrl: './dataset-list.component.html',
})
export class DatasetListComponent implements OnInit {
  private studioService = inject(AIStudioService);
  private dialog = inject(MatDialog);
  private toastr = inject(ToastrService);

  datasets = signal<DatasetResponse[]>([]);
  displayedColumns = ['name', 'category', 'image_count', 'status', 'created_at', 'actions'];

  ngOnInit(): void { this.loadDatasets(); }

  loadDatasets(): void {
    this.studioService.listDatasets().subscribe({
      next: (data) => this.datasets.set(data),
      error: (err) => this.toastr.error(err.error?.detail || 'Failed to load datasets', 'Error'),
    });
  }

  openCreateDialog(): void {
    this.dialog.open(DatasetCreateDialogComponent, { width: '450px' })
      .afterClosed().subscribe((result) => { if (result) this.loadDatasets(); });
  }

  openUploadDialog(dataset: DatasetResponse): void {
    this.dialog.open(DatasetUploadDialogComponent, { width: '500px', data: dataset })
      .afterClosed().subscribe((result) => { if (result) this.loadDatasets(); });
  }

  deleteDataset(id: string): void {
    if (!confirm('Are you sure you want to delete this dataset?')) return;
    this.studioService.deleteDataset(id).subscribe({
      next: () => { this.toastr.success('Dataset deleted', 'Success'); this.loadDatasets(); },
      error: (err) => this.toastr.error(err.error?.detail || 'Failed to delete', 'Error'),
    });
  }
}
