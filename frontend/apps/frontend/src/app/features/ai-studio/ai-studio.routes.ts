import { Routes } from '@angular/router';
import { aiStudioFeatureGuard } from '@app/core/guards/ai-studio-feature.guard';
import { AiStudioLayoutComponent } from './ai-studio-layout.component';

export const AI_STUDIO_ROUTES: Routes = [
  {
    path: '',
    component: AiStudioLayoutComponent,
    canActivate: [aiStudioFeatureGuard],
    children: [
      { path: '', redirectTo: 'playground', pathMatch: 'full' },
      {
        path: 'playground',
        loadComponent: () =>
          import('./playground/playground.component').then((m) => m.PlaygroundComponent),
      },
      {
        path: 'datasets',
        loadComponent: () =>
          import('./datasets/dataset-list.component').then((m) => m.DatasetListComponent),
      },
      {
        path: 'datasets/:id',
        loadComponent: () =>
          import('./datasets/dataset-detail.component').then((m) => m.DatasetDetailComponent),
      },
      {
        path: 'datasets/:id/annotate/:imageIndex',
        loadComponent: () =>
          import('./datasets/annotation-editor.component').then((m) => m.AnnotationEditorComponent),
      },
      {
        path: 'training',
        loadComponent: () =>
          import('./training/training-list.component').then((m) => m.TrainingListComponent),
      },
      {
        path: 'training/:id',
        loadComponent: () =>
          import('./training/training-detail.component').then((m) => m.TrainingDetailComponent),
      },
      {
        path: 'compare',
        loadComponent: () =>
          import('./compare/model-compare.component').then((m) => m.ModelCompareComponent),
      },
      {
        path: 'drift-alerts',
        loadComponent: () =>
          import('./drift-alerts/drift-alerts.component').then((m) => m.DriftAlertsComponent),
      },
    ],
  },
];
