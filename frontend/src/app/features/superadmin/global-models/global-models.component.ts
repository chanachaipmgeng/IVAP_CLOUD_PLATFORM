import { Component, inject, OnInit, signal } from '@angular/core';
import { MatTableModule } from '@angular/material/table';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatChipsModule } from '@angular/material/chips';
import { MatDialog } from '@angular/material/dialog';
import { APP_DIALOG_DEFAULTS } from '../../../core/dialog/app-dialog-defaults';
import { ToastrService } from 'ngx-toastr';
import { AIModelService } from '../../../core/services/ai-model.service';
import { AIModelResponse } from '../../../core/models';
import { AIModelDialogComponent } from './ai-model-dialog.component';

@Component({
  selector: 'app-global-models',
  standalone: true,
  imports: [MatTableModule, MatButtonModule, MatIconModule, MatChipsModule],
  templateUrl: './global-models.component.html',
})
export class GlobalModelsComponent implements OnInit {
  private aiModelService = inject(AIModelService);
  private dialog = inject(MatDialog);
  private toastr = inject(ToastrService);
  models = signal<AIModelResponse[]>([]);
  displayedColumns = ['name', 'model_type', 'version', 'is_active', 'actions'];

  ngOnInit(): void { this.loadModels(); }

  loadModels(): void {
    this.aiModelService.list().subscribe({
      next: (data) => this.models.set(data),
      error: (err) => this.toastr.error(err.error?.detail || 'Failed to load models', 'Error'),
    });
  }

  openDialog(model?: AIModelResponse): void {
    this.dialog.open(AIModelDialogComponent, { ...APP_DIALOG_DEFAULTS, data: model ?? null })
      .afterClosed().subscribe((result) => { if (result) this.loadModels(); });
  }
}
