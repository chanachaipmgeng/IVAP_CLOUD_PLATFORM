import { Component } from '@angular/core';
import { RouterOutlet } from '@angular/router';
import { TranslateModule } from '@ngx-translate/core';
import { SuperadminOpsNavComponent } from './superadmin-ops-nav.component';

/** Wraps each ops route (observability, logs, audit, feature-flags) with a shared left rail. */
@Component({
  selector: 'app-superadmin-ops-layout',
  standalone: true,
  imports: [RouterOutlet, TranslateModule, SuperadminOpsNavComponent],
  templateUrl: './superadmin-ops-layout.component.html',
  styleUrl: './superadmin-ops-layout.component.scss',
})
export class SuperadminOpsLayoutComponent {}
