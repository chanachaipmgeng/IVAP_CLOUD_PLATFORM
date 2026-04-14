import { Component, inject } from '@angular/core';
import { ChildrenOutletContexts, RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { MatSidenavModule } from '@angular/material/sidenav';
import { MatToolbarModule } from '@angular/material/toolbar';
import { MatListModule } from '@angular/material/list';
import { MatIconModule } from '@angular/material/icon';
import { MatButtonModule } from '@angular/material/button';
import { AuthService } from '../../core/services/auth.service';
import { routeFadeAnimation } from '../../core/animations/route.animation';

@Component({
  selector: 'app-superadmin-layout',
  standalone: true,
  imports: [
    RouterOutlet, RouterLink, RouterLinkActive,
    MatSidenavModule, MatToolbarModule, MatListModule, MatIconModule, MatButtonModule,
  ],
  templateUrl: './superadmin-layout.component.html',
  animations: [routeFadeAnimation],
})
export class SuperadminLayoutComponent {
  private authService = inject(AuthService);
  private contexts = inject(ChildrenOutletContexts);

  navItems = [
    { path: '/superadmin/companies', icon: 'business', label: 'Companies' },
    { path: '/superadmin/users', icon: 'groups', label: 'All Users' },
    { path: '/superadmin/models', icon: 'model_training', label: 'AI Models' },
    { path: '/superadmin/observability', icon: 'monitoring', label: 'Observability' },
    { path: '/superadmin/logs', icon: 'receipt_long', label: 'System Logs' },
    { path: '/superadmin/audit-logs', icon: 'history', label: 'Audit Logs' },
    { path: '/superadmin/feature-flags', icon: 'toggle_on', label: 'Feature Flags' },
  ];

  getRouteAnimationData() {
    return this.contexts.getContext('primary')?.route?.snapshot?.url;
  }

  logout(): void {
    this.authService.logout();
  }
}
