import { Component, inject, signal, OnInit, DestroyRef } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  ChildrenOutletContexts,
  Router,
  RouterLink,
  RouterLinkActive,
  RouterOutlet,
} from '@angular/router';
import { MatSidenavModule } from '@angular/material/sidenav';
import { MatToolbarModule } from '@angular/material/toolbar';
import { MatListModule } from '@angular/material/list';
import { MatIconModule } from '@angular/material/icon';
import { MatButtonModule } from '@angular/material/button';
import { MatBadgeModule } from '@angular/material/badge';
import { ToastrService } from 'ngx-toastr';
import { AuthService } from '../../core/services/auth.service';
import { EventService } from '../../core/services/event.service';
import { WebSocketService } from '../../core/services/websocket.service';
import { UserResponse } from '../../core/models';
import { routeFadeAnimation } from '../../core/animations/route.animation';

@Component({
  selector: 'app-tenant-layout',
  standalone: true,
  imports: [
    RouterOutlet, RouterLink, RouterLinkActive,
    MatSidenavModule, MatToolbarModule, MatListModule, MatIconModule, MatButtonModule, MatBadgeModule,
  ],
  templateUrl: './tenant-layout.component.html',
  animations: [routeFadeAnimation],
})
export class TenantLayoutComponent implements OnInit {
  private authService = inject(AuthService);
  private eventService = inject(EventService);
  private wsService = inject(WebSocketService);
  private toastr = inject(ToastrService);
  private destroyRef = inject(DestroyRef);
  private router = inject(Router);
  private contexts = inject(ChildrenOutletContexts);
  private alertSound: HTMLAudioElement | null = null;

  currentUser = signal<UserResponse | null>(null);
  pendingAlarmCount = signal(0);

  navItems = [
    { path: '/app/dashboard', icon: 'dashboard', label: 'Dashboard' },
    { path: '/app/locations', icon: 'location_on', label: 'Locations' },
    { path: '/app/video-wall', icon: 'grid_view', label: 'Video wall' },
    { path: '/app/cameras', icon: 'videocam', label: 'Cameras' },
    { path: '/app/pipelines', icon: 'account_tree', label: 'Pipelines' },
    { path: '/app/algorithms', icon: 'psychology', label: 'AI Algorithms' },
    { path: '/app/ai-studio/playground', icon: 'science', label: 'AI Studio' },
    { path: '/app/ai-studio/datasets', icon: 'folder_open', label: 'Datasets' },
    { path: '/app/ai-studio/training', icon: 'model_training', label: 'Training' },
    { path: '/app/face-monitor', icon: 'face_retouching_natural', label: 'Face Monitor' },
    { path: '/app/events', icon: 'notifications', label: 'Events', badge: true },
    { path: '/app/users', icon: 'people', label: 'Users' },
    { path: '/app/settings', icon: 'settings', label: 'Settings' },
  ];

  ngOnInit(): void {
    this.authService.getMe().subscribe({
      next: (user) => this.currentUser.set(user),
    });

    this.eventService.getPendingCount().subscribe({
      next: (res) => this.pendingAlarmCount.set(res.count),
    });

    try {
      this.alertSound = new Audio('assets/sounds/alert.mp3');
      this.alertSound.volume = 0.5;
    } catch { /* audio not available */ }

    this.wsService.connectEvents().pipe(
      takeUntilDestroyed(this.destroyRef),
    ).subscribe({
      next: (event) => {
        const status = event['status'] as string;
        if (status && status !== 'pending') return;

        this.pendingAlarmCount.update(c => c + 1);

        // Video wall shows its own toast + sound for detections while on that route.
        if (this.router.url.includes('/app/video-wall')) {
          return;
        }

        const eventType = (event['event_type'] as string) || 'Detection';
        const confidence = event['confidence'] as number;
        const confStr = confidence != null ? ` (${(confidence * 100).toFixed(0)}%)` : '';

        this.toastr.warning(
          `${eventType}${confStr}`,
          'AI Detection Alert',
          { timeOut: 6000, progressBar: true },
        );

        try { this.alertSound?.play(); } catch { /* blocked by browser */ }
      },
    });
  }

  getRouteAnimationData() {
    return this.contexts.getContext('primary')?.route?.snapshot?.url;
  }

  logout(): void {
    this.authService.logout();
  }
}
