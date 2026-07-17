import { Component } from '@angular/core';
import { RouterOutlet } from '@angular/router';
import { SuperadminOpsNavComponent } from './superadmin-ops-nav.component';
import { PageHeaderComponent } from '@app/shared/components/page-header/page-header.component';

/** Wraps each ops route (observability, logs, audit, feature-flags) with a shared left rail. */
@Component({
  selector: 'app-superadmin-ops-layout',
  standalone: true,
  imports: [RouterOutlet, SuperadminOpsNavComponent, PageHeaderComponent],
  templateUrl: './superadmin-ops-layout.component.html',
  styleUrl: './superadmin-ops-layout.component.scss',
})
export class SuperadminOpsLayoutComponent {}
