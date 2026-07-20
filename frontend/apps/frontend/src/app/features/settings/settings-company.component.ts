import { Component } from '@angular/core';
import { TranslateModule } from '@ngx-translate/core';
import { CompanyProfilePanelComponent } from '@app/shared/components/company-profile-panel/company-profile-panel.component';
import { SettingsSectionHeaderComponent } from '@app/shared/components/settings-section-header/settings-section-header.component';

/** @deprecated Prefer `/app/company` — kept for deep links from Settings rail. */
@Component({
  selector: 'app-settings-company',
  standalone: true,
  imports: [TranslateModule, SettingsSectionHeaderComponent, CompanyProfilePanelComponent],
  template: `
    <app-settings-section-header
      titleKey="SETTINGS.COMPANY_TAB"
      [subtitleKey]="'SETTINGS.COMPANY_SUBTITLE'"
    />
    <app-company-profile-panel />
  `,
})
export class SettingsCompanyComponent {}
