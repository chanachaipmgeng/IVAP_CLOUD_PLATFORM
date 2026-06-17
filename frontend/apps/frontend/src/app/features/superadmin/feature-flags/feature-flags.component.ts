import { Component, inject, OnInit, signal } from '@angular/core';
import { MatSlideToggleModule } from '@angular/material/slide-toggle';
import { MatIconModule } from '@angular/material/icon';
import { MatButtonModule } from '@angular/material/button';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { ToastrService } from 'ngx-toastr';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { SuperadminPlatformService } from '../../../core/services/superadmin-platform.service';
import { PageHeaderComponent } from '@app/shared/components/page-header/page-header.component';

@Component({
  selector: 'app-feature-flags',
  standalone: true,
  host: {
    class: 'ivap-m3-native block',
  },
  imports: [
    MatSlideToggleModule,
    MatIconModule,
    MatButtonModule,
    MatProgressSpinnerModule,
    TranslateModule,
    PageHeaderComponent,
  ],
  templateUrl: './feature-flags.component.html',
})
export class FeatureFlagsComponent implements OnInit {
  private platform = inject(SuperadminPlatformService);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);

  loading = signal(true);
  saving = signal<string | null>(null);
  flags = signal<{ name: string; enabled: boolean }[]>([]);

  ngOnInit(): void {
    this.load();
  }

  load(): void {
    this.loading.set(true);
    this.platform.getFeatureFlags().subscribe({
      next: (map) => {
        const rows = Object.keys(map)
          .sort()
          .map((name) => ({ name, enabled: map[name] }));
        this.flags.set(rows);
        this.loading.set(false);
      },
      error: (err) => {
        this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR'), this.translate.instant('TOAST.ERROR'));
        this.loading.set(false);
      },
    });
  }

  onToggle(name: string, enabled: boolean): void {
    this.saving.set(name);
    this.platform.setFeatureFlag(name, enabled).subscribe({
      next: () => {
        this.flags.update((rows) => rows.map((r) => (r.name === name ? { ...r, enabled } : r)));
        this.saving.set(null);
        this.toastr.success(`${name} is now ${enabled ? 'on' : 'off'}`, this.translate.instant('TOAST.SUCCESS'));
      },
      error: (err) => {
        this.saving.set(null);
        this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR'), this.translate.instant('TOAST.ERROR'));
        this.load();
      },
    });
  }
}
