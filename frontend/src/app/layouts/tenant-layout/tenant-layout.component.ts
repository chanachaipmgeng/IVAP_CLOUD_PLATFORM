import { Component, inject, OnInit, OnDestroy } from '@angular/core';
import { RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { MatSidenavModule } from '@angular/material/sidenav';
import { MatToolbarModule } from '@angular/material/toolbar';
import { MatListModule } from '@angular/material/list';
import { MatIconModule } from '@angular/material/icon';
import { MatButtonModule } from '@angular/material/button';
import { MatBadgeModule } from '@angular/material/badge';
import { Subscription } from 'rxjs';
import { ToastrService } from 'ngx-toastr';
import { AuthService } from '../../core/services/auth.service';
import { EventService } from '../../core/services/event.service';
import { WebSocketService } from '../../core/services/websocket.service';
import { UserResponse } from '../../core/models';

@Component({
  selector: 'app-tenant-layout',
  standalone: true,
  imports: [
    RouterOutlet, RouterLink, RouterLinkActive,
    MatSidenavModule, MatToolbarModule, MatListModule, MatIconModule, MatButtonModule, MatBadgeModule,
  ],
  templateUrl: './tenant-layout.component.html',
})
export class TenantLayoutComponent implements OnInit, OnDestroy {
  private authService = inject(AuthService);
  private eventService = inject(EventService);
  private wsService = inject(WebSocketService);
  private toastr = inject(ToastrService);
  private eventSub: Subscription | null = null;
  private alertSound: HTMLAudioElement | null = null;

  currentUser: UserResponse | null = null;
  pendingAlarmCount = 0;

  navItems = [
    { path: '/app/dashboard', icon: 'dashboard', label: 'Dashboard' },
    { path: '/app/locations', icon: 'location_on', label: 'Locations' },
    { path: '/app/cameras', icon: 'videocam', label: 'Cameras' },
    { path: '/app/pipelines', icon: 'account_tree', label: 'Pipelines' },
    { path: '/app/algorithms', icon: 'psychology', label: 'AI Algorithms' },
    { path: '/app/events', icon: 'notifications', label: 'Events', badge: true },
    { path: '/app/users', icon: 'people', label: 'Users' },
    { path: '/app/settings', icon: 'settings', label: 'Settings' },
  ];

  ngOnInit(): void {
    this.authService.getMe().subscribe({
      next: (user) => (this.currentUser = user),
    });

    this.eventService.getPendingCount().subscribe({
      next: (res) => (this.pendingAlarmCount = res.count),
    });

    try {
      this.alertSound = new Audio('assets/sounds/alert.mp3');
      this.alertSound.volume = 0.5;
    } catch {
      // audio not available
    }

    this.eventSub = this.wsService.connectEvents().subscribe({
      next: (event) => {
        this.pendingAlarmCount++;
        const eventType = (event['event_type'] as string) || 'Detection';
        const confidence = event['confidence'] as number;
        const confStr = confidence != null ? ` (${(confidence * 100).toFixed(0)}%)` : '';

        this.toastr.warning(
          `${eventType}${confStr}`,
          'AI Detection Alert',
          { timeOut: 6000, progressBar: true },
        );

        try {
          this.alertSound?.play();
        } catch {
          // audio play blocked by browser policy
        }
      },
    });
  }

  ngOnDestroy(): void {
    this.eventSub?.unsubscribe();
  }

  logout(): void {
    this.authService.logout();
  }
}
