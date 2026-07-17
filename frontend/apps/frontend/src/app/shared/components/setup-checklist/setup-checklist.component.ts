import { Component, computed, inject, signal, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { RouterModule } from '@angular/router';
import { MatCardModule } from '@angular/material/card';
import { MatIconModule } from '@angular/material/icon';
import { MatButtonModule } from '@angular/material/button';
import { MatDividerModule } from '@angular/material/divider';
import { MatTooltipModule } from '@angular/material/tooltip';
import { TranslateModule } from '@ngx-translate/core';
import { forkJoin, of } from 'rxjs';
import { catchError } from 'rxjs/operators';
import { LocationService } from '../../../core/services/location.service';
import { CameraService } from '../../../core/services/camera.service';
import { PipelineService } from '../../../core/services/pipeline.service';

const DISMISS_KEY = 'ivap_setup_checklist_dismissed';

@Component({
  selector: 'app-setup-checklist',
  standalone: true,
  imports: [
    CommonModule,
    RouterModule,
    MatCardModule,
    MatIconModule,
    MatButtonModule,
    MatDividerModule,
    MatTooltipModule,
    TranslateModule,
  ],
  templateUrl: './setup-checklist.component.html',
  styleUrl: './setup-checklist.component.scss',
})
export class SetupChecklistComponent implements OnInit {
  private locationService = inject(LocationService);
  private cameraService = inject(CameraService);
  private pipelineService = inject(PipelineService);

  loading = signal(true);
  dismissed = signal(localStorage.getItem(DISMISS_KEY) === 'true');

  hasLocation = signal(false);
  hasCamera = signal(false);
  hasRunningPipeline = signal(false);
  hasTestedNotification = signal(false);

  stepsComplete = computed(() => {
    let count = 0;
    if (this.hasLocation()) count++;
    if (this.hasCamera()) count++;
    if (this.hasRunningPipeline()) count++;
    if (this.hasTestedNotification()) count++;
    return count;
  });

  isCompleted = computed(() => this.stepsComplete() === 4);

  visible = computed(() => !this.loading() && !this.isCompleted() && !this.dismissed());

  ngOnInit() {
    this.checkStatus();
  }

  dismiss() {
    localStorage.setItem(DISMISS_KEY, 'true');
    this.dismissed.set(true);
  }

  private checkStatus() {
    this.loading.set(true);

    const tested = localStorage.getItem('notification_tested') === 'true';
    this.hasTestedNotification.set(tested);

    forkJoin({
      locations: this.locationService.list().pipe(catchError(() => of([]))),
      cameras: this.cameraService.list().pipe(catchError(() => of([]))),
      pipelines: this.pipelineService.listPaged({ limit: 50 }).pipe(catchError(() => of({ items: [], total: 0 }))),
    }).subscribe({
      next: (results) => {
        this.hasLocation.set(results.locations.length > 0);
        this.hasCamera.set(results.cameras.length > 0);

        const pipelines = results.pipelines.items || [];
        this.hasRunningPipeline.set(pipelines.some((p) => p.status === 'running'));

        this.loading.set(false);
      },
      error: () => {
        this.loading.set(false);
      },
    });
  }

  markNotificationTested() {
    localStorage.setItem('notification_tested', 'true');
    this.hasTestedNotification.set(true);
  }
}
