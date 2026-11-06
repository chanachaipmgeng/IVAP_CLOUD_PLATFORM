import { Component, inject, OnInit, signal, viewChild } from '@angular/core';
import { RouterLink } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { TranslateModule } from '@ngx-translate/core';
import { CanComponentDeactivate } from '@app/core/guards/unsaved-changes.guard';
import { RbacService } from '@app/core/services/rbac.service';
import { PageHeaderComponent } from '@app/shared/components/page-header/page-header.component';
import { CompanyProfilePanelComponent } from '@app/shared/components/company-profile-panel/company-profile-panel.component';

@Component({
  selector: 'app-company-general',
  standalone: true,
  imports: [
    RouterLink,
    MatButtonModule,
    MatIconModule,
    TranslateModule,
    PageHeaderComponent,
    CompanyProfilePanelComponent,
  ],
  templateUrl: './company-general.component.html',
})
export class CompanyGeneralComponent implements OnInit, CanComponentDeactivate {
  private rbac = inject(RbacService);
  private panel = viewChild(CompanyProfilePanelComponent);

  readonly canEdit = signal(false);

  ngOnInit(): void {
    this.rbac.ensureLoaded().subscribe(() => {
      this.canEdit.set(this.rbac.hasPermission('settings:write'));
    });
  }

  canDeactivate(): boolean {
    return !this.panel()?.isDirty();
  }
}
