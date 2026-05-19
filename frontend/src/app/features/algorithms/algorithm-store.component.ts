import { Component, inject, OnInit, signal } from '@angular/core';
import { MatCardModule } from '@angular/material/card';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatChipsModule } from '@angular/material/chips';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatDialog } from '@angular/material/dialog';
import { APP_DIALOG_DEFAULTS } from '../../core/dialog/app-dialog-defaults';
import { FormsModule } from '@angular/forms';
import { Router } from '@angular/router';
import { TranslateModule } from '@ngx-translate/core';
import { AlgorithmService } from '../../core/services/algorithm.service';
import { AlgorithmCategory, AlgorithmDefinition } from '../../core/models';
import { AlgorithmDetailDialogComponent } from './algorithm-detail-dialog.component';

const CATEGORY_LABELS: Record<string, string> = {
  safety_ppe: 'Safety & PPE',
  fire_hazard: 'Fire & Hazard',
  intrusion_security: 'Intrusion & Security',
  behavior_analysis: 'Behavior Analysis',
  crowd_counting: 'Crowd & Counting',
  vehicle_traffic: 'Vehicle & Traffic',
  environmental: 'Environmental',
  industrial_equipment: 'Industrial Equipment',
  face_recognition: 'Face Recognition',
  object_detection: 'Object Detection',
  maritime: 'Maritime',
  custom: 'Custom',
};

@Component({
  selector: 'app-algorithm-store',
  standalone: true,
  imports: [
    MatCardModule,
    MatButtonModule,
    MatIconModule,
    MatChipsModule,
    MatFormFieldModule,
    MatInputModule,
    FormsModule,
    TranslateModule,
  ],
  templateUrl: './algorithm-store.component.html',
})
export class AlgorithmStoreComponent implements OnInit {
  private algorithmService = inject(AlgorithmService);
  private dialog = inject(MatDialog);
  private router = inject(Router);

  algorithms = signal<AlgorithmDefinition[]>([]);
  filteredAlgorithms = signal<AlgorithmDefinition[]>([]);
  categories = signal<AlgorithmCategory[]>([]);
  selectedCategory = signal('');
  searchQuery = signal('');

  ngOnInit(): void {
    this.algorithmService.getCategories().subscribe({
      next: (cats) => this.categories.set(cats),
    });
    this.loadAlgorithms();
  }

  loadAlgorithms(): void {
    this.algorithmService.list({
      category: this.selectedCategory() || undefined,
      search: this.searchQuery() || undefined,
    }).subscribe({
      next: (data) => {
        this.algorithms.set(data);
        this.filteredAlgorithms.set(data);
      },
    });
  }

  selectCategory(category: string): void {
    this.selectedCategory.set(this.selectedCategory() === category ? '' : category);
    this.loadAlgorithms();
  }

  onSearch(): void {
    this.loadAlgorithms();
  }

  getCategoryLabel(cat: string): string {
    return CATEGORY_LABELS[cat] || cat;
  }

  openDetail(algo: AlgorithmDefinition): void {
    this.dialog.open(AlgorithmDetailDialogComponent, { ...APP_DIALOG_DEFAULTS, data: algo });
  }

  /** Phase 2.5 — quick-action: deep-link to pipelines with this algorithm preseeded. */
  applyToPipeline(algo: AlgorithmDefinition): void {
    void this.router.navigate(['/app/pipelines'], {
      queryParams: { prefill_algorithm: algo.code },
    });
  }
}
