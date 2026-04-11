import { Component, inject, OnInit, signal } from '@angular/core';
import { MatTableModule } from '@angular/material/table';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatChipsModule } from '@angular/material/chips';
import { AIModelService } from '../../../core/services/ai-model.service';
import { AIModelResponse } from '../../../core/models';

@Component({
  selector: 'app-global-models',
  standalone: true,
  imports: [MatTableModule, MatButtonModule, MatIconModule, MatChipsModule],
  templateUrl: './global-models.component.html',
})
export class GlobalModelsComponent implements OnInit {
  private aiModelService = inject(AIModelService);
  models = signal<AIModelResponse[]>([]);
  displayedColumns = ['name', 'model_type', 'version', 'is_active', 'actions'];

  ngOnInit(): void {
    this.aiModelService.list().subscribe({
      next: (data) => this.models.set(data),
    });
  }
}
