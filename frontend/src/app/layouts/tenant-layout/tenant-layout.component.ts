import { Component, inject, OnInit } from '@angular/core';
import { RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { MatSidenavModule } from '@angular/material/sidenav';
import { MatToolbarModule } from '@angular/material/toolbar';
import { MatListModule } from '@angular/material/list';
import { MatIconModule } from '@angular/material/icon';
import { MatButtonModule } from '@angular/material/button';
import { AuthService } from '../../core/services/auth.service';
import { UserResponse } from '../../core/models';

@Component({
  selector: 'app-tenant-layout',
  standalone: true,
  imports: [
    RouterOutlet, RouterLink, RouterLinkActive,
    MatSidenavModule, MatToolbarModule, MatListModule, MatIconModule, MatButtonModule,
  ],
  templateUrl: './tenant-layout.component.html',
})
export class TenantLayoutComponent implements OnInit {
  private authService = inject(AuthService);
  currentUser: UserResponse | null = null;

  navItems = [
    { path: '/app/dashboard', icon: 'dashboard', label: 'Dashboard' },
    { path: '/app/locations', icon: 'location_on', label: 'Locations' },
    { path: '/app/cameras', icon: 'videocam', label: 'Cameras' },
    { path: '/app/pipelines', icon: 'account_tree', label: 'Pipelines' },
    { path: '/app/events', icon: 'notifications', label: 'Events' },
    { path: '/app/users', icon: 'people', label: 'Users' },
    { path: '/app/settings', icon: 'settings', label: 'Settings' },
  ];

  ngOnInit(): void {
    this.authService.getMe().subscribe({
      next: (user) => (this.currentUser = user),
    });
  }

  logout(): void {
    this.authService.logout();
  }
}
