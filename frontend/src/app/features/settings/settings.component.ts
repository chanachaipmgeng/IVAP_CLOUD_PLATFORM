import { Component, inject, OnInit, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule } from '@angular/forms';
import { MatTabsModule } from '@angular/material/tabs';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatSlideToggleModule } from '@angular/material/slide-toggle';
import { ToastrService } from 'ngx-toastr';
import { SettingService } from '../../core/services/setting.service';
import { CompanySettingResponse } from '../../core/models';

@Component({
  selector: 'app-settings',
  standalone: true,
  imports: [
    ReactiveFormsModule, MatTabsModule, MatFormFieldModule,
    MatInputModule, MatButtonModule, MatIconModule, MatSlideToggleModule,
  ],
  templateUrl: './settings.component.html',
})
export class SettingsComponent implements OnInit {
  private fb = inject(FormBuilder);
  private settingService = inject(SettingService);
  private toastr = inject(ToastrService);

  settings = signal<CompanySettingResponse | null>(null);

  notificationForm = this.fb.group({
    line_notify_token: [''],
    webhook_url: [''],
    notification_enabled: [false],
  });

  aiConfigForm = this.fb.group({
    confidence_threshold: [0.5],
    nms_threshold: [0.4],
  });

  ngOnInit(): void {
    this.settingService.get().subscribe({
      next: (data) => {
        this.settings.set(data);
        this.notificationForm.patchValue({
          line_notify_token: data.line_notify_token ?? '',
          webhook_url: data.webhook_url ?? '',
          notification_enabled: data.notification_enabled,
        });
        if (data.ai_default_config) {
          this.aiConfigForm.patchValue(data.ai_default_config as Record<string, number>);
        }
      },
    });
  }

  saveNotifications(): void {
    const raw = this.notificationForm.getRawValue();
    const data = {
      line_notify_token: raw.line_notify_token || undefined,
      webhook_url: raw.webhook_url || undefined,
      notification_enabled: raw.notification_enabled ?? undefined,
    };
    this.settingService.updateNotifications(data).subscribe({
      next: () => this.toastr.success('Notification settings saved', 'Settings'),
      error: () => this.toastr.error('Failed to save notification settings', 'Error'),
    });
  }

  saveAIConfig(): void {
    this.settingService.updateAIConfig({
      ai_default_config: this.aiConfigForm.getRawValue(),
    }).subscribe({
      next: () => this.toastr.success('AI config saved', 'Settings'),
      error: () => this.toastr.error('Failed to save AI config', 'Error'),
    });
  }
}
