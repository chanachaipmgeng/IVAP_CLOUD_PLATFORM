import { Routes } from '@angular/router';
import { CamerasLayoutComponent } from './cameras-layout.component';

export const CAMERAS_ROUTES: Routes = [
  {
    path: 'ingest/:feedId',
    loadComponent: () =>
      import('./browser-camera-ingest.component').then((m) => m.BrowserCameraIngestComponent),
  },
  {
    path: '',
    component: CamerasLayoutComponent,
    children: [
      { path: '', pathMatch: 'full', redirectTo: 'list' },
      {
        path: 'list',
        loadComponent: () =>
          import('./camera-list.component').then((m) => m.CameraListComponent),
      },
      {
        path: 'health',
        loadComponent: () =>
          import('./camera-health.component').then((m) => m.CameraHealthComponent),
      },
    ],
  },
];
