import { Component, inject } from '@angular/core';
import { RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { MatSidenavModule } from '@angular/material/sidenav';
import { MatToolbarModule } from '@angular/material/toolbar';
import { MatListModule } from '@angular/material/list';
import { MatIconModule } from '@angular/material/icon';
import { MatButtonModule } from '@angular/material/button';
import { AuthService } from '../../core/services/auth.service';

@Component({
  selector: 'app-superadmin-layout',
  standalone: true,
  imports: [
    RouterOutlet, RouterLink, RouterLinkActive,
    MatSidenavModule, MatToolbarModule, MatListModule, MatIconModule, MatButtonModule,
  ],
  templateUrl: './superadmin-layout.component.html',
})
export class SuperadminLayoutComponent {
  private authService = inject(AuthService);

  navItems = [
    { path: '/superadmin/companies', icon: 'business', label: 'Companies' },
    { path: '/superadmin/models', icon: 'model_training', label: 'AI Models' },
    { path: '/superadmin/logs', icon: 'receipt_long', label: 'System Logs' },
  ];

  logout(): void {
    this.authService.logout();
  }
}
