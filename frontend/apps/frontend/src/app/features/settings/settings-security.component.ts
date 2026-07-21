import { Component, computed, inject, signal } from '@angular/core';
import { UpperCasePipe } from '@angular/common';
import { ReactiveFormsModule } from '@angular/forms';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatButtonModule } from '@angular/material/button';
import { MatCheckboxModule } from '@angular/material/checkbox';
import { MatIconModule } from '@angular/material/icon';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { ToastrService } from 'ngx-toastr';
import { SettingsPageService } from './settings-page.service';
import { SettingsSectionHeaderComponent } from '@app/shared/components/settings-section-header/settings-section-header.component';
import { IvapFormFieldDirective } from '@app/shared/components/ivap-form-field/ivap-form-field.directive';
import { SettingService } from '@app/core/services/setting.service';
import { SecurityPolicy } from '@app/core/models';

@Component({
  selector: 'app-settings-security',
  standalone: true,
  host: {
    class: 'ivap-m3-native block',
  },
  imports: [
    ReactiveFormsModule,
    UpperCasePipe,
    MatFormFieldModule,
    MatInputModule,
    MatButtonModule,
    MatCheckboxModule,
    MatIconModule,
    TranslateModule,
    SettingsSectionHeaderComponent,
    IvapFormFieldDirective,
  ],
  templateUrl: './settings-security.component.html',
})
export class SettingsSecurityComponent {
  readonly page = inject(SettingsPageService);
  private settingService = inject(SettingService);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);

  readonly policy = signal<SecurityPolicy | null>(null);
  readonly saving = signal(false);
  /** Working copy — the checkboxes edit this; `policy()` stays as loaded. */
  private selected = signal<string[]>([]);

  readonly dirty = computed(() => {
    const loaded = [...(this.policy()?.mfa_required_roles ?? [])].sort();
    const now = [...this.selected()].sort();
    return loaded.join(',') !== now.join(',');
  });

  constructor() {
    this.settingService.getSecurityPolicy().subscribe({
      next: (pol) => {
        this.policy.set(pol);
        this.selected.set([...pol.mfa_required_roles]);
      },
      error: () => this.policy.set(null),
    });
  }

  isRequired(role: string): boolean {
    return this.selected().includes(role);
  }

  /** Roles mandated deploy-wide cannot be unticked by a tenant admin. */
  isPlatformLocked(role: string): boolean {
    return (this.policy()?.platform_required_roles ?? []).includes(role);
  }

  toggleRole(role: string, checked: boolean): void {
    if (this.isPlatformLocked(role)) return;
    const next = new Set(this.selected());
    if (checked) next.add(role);
    else next.delete(role);
    this.selected.set([...next]);
  }

  saveMfaPolicy(): void {
    this.saving.set(true);
    // Send only the tenant layer; the API re-applies the platform floor on read.
    const tenantRoles = this.selected().filter((r) => !this.isPlatformLocked(r));
    this.settingService.updateSecurityPolicy(tenantRoles).subscribe({
      next: (pol) => {
        this.saving.set(false);
        this.policy.set(pol);
        this.selected.set([...pol.mfa_required_roles]);
        this.toastr.success(
          this.translate.instant('SETTINGS.MFA_POLICY_SAVED'),
          this.translate.instant('TOAST.SETTINGS_TITLE'),
        );
      },
      error: (err) => {
        this.saving.set(false);
        this.toastr.error(err.error?.detail || this.translate.instant('COMMON.ERROR'));
      },
    });
  }
}
