import { Routes } from '@angular/router';
import { LiveLayoutComponent } from './live-layout.component';

export const LIVE_ROUTES: Routes = [
  {
    path: '',
    component: LiveLayoutComponent,
    children: [
      { path: '', pathMatch: 'full', redirectTo: 'wall' },
      // Live overview was merged into the Command Center (2026-08).
      { path: 'overview', redirectTo: '/app/command-center' },
      {
        path: 'wall',
        loadComponent: () =>
          import('../video-wall/video-wall.component').then((m) => m.VideoWallComponent),
      },
      {
        path: 'playback',
        loadComponent: () =>
          import('../playback/playback.component').then((m) => m.PlaybackComponent),
      },
      {
        path: ':pipelineId',
        data: { hideHubHeader: true, liveStreamLayout: true },
        loadComponent: () =>
          import('../live-stream/live-stream.component').then((m) => m.LiveStreamComponent),
      },
    ],
  },
];
