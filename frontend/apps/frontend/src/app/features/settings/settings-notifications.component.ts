import { Component, computed, inject, signal } from '@angular/core';
import { ReactiveFormsModule } from '@angular/forms';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { MatSliderModule } from '@angular/material/slider';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatSlideToggleModule } from '@angular/material/slide-toggle';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { ToastrService } from 'ngx-toastr';
import { finalize } from 'rxjs';
import { SettingsPageService } from './settings-page.service';
import { SettingsSectionHeaderComponent } from '@app/shared/components/settings-section-header/settings-section-header.component';
import { IvapFormFieldDirective } from '@app/shared/components/ivap-form-field/ivap-form-field.directive';
import { AlertSoundService } from '@app/core/services/alert-sound.service';
import { SettingService } from '@app/core/services/setting.service';
import { RbacService } from '@app/core/services/rbac.service';
import {
  ALERT_SOUND_CATALOG,
  ALERT_SOUND_EVENT_TYPES,
} from '@app/core/config/alert-sound-catalog';
import {
  MAX_EVENT_TOAST_SECONDS,
  MIN_EVENT_TOAST_SECONDS,
} from '@app/core/config/event-toast.config';

const INHERIT = '__inherit__';

@Component({
  selector: 'app-settings-notifications',
  standalone: true,
  host: {
    class: 'ivap-m3-native block',
  },
  imports: [
    ReactiveFormsModule,
    MatFormFieldModule,
    MatInputModule,
    MatSelectModule,
    MatSliderModule,
    MatButtonModule,
    MatIconModule,
    MatSlideToggleModule,
    MatProgressSpinnerModule,
    TranslateModule,
    SettingsSectionHeaderComponent,
    IvapFormFieldDirective,
  ],
  templateUrl: './settings-notifications.component.html',
})
export class SettingsNotificationsComponent {
  readonly page = inject(SettingsPageService);
  readonly sound = inject(AlertSoundService);
  private readonly settingService = inject(SettingService);
  private readonly rbac = inject(RbacService);
  private readonly toastr = inject(ToastrService);
  private readonly translate = inject(TranslateService);

  readonly soundCatalog = ALERT_SOUND_CATALOG;
  readonly soundEventTypes = ALERT_SOUND_EVENT_TYPES;
  readonly savingRegistry = signal(false);
  readonly uploadingSound = signal(false);
  readonly canEditRegistry = computed(() => this.rbac.hasPermission('settings:write'));
  readonly inheritValue = INHERIT;
  readonly toastMin = MIN_EVENT_TOAST_SECONDS;
  readonly toastMax = MAX_EVENT_TOAST_SECONDS;

  constructor() {
    if (!this.sound.registryLoaded()) {
      this.sound.loadRegistry();
    }
  }

  /** Slider emits 0-100; store as 0-1 (per-device). */
  onVolumeInput(value: number): void {
    this.sound.setVolume((value ?? 0) / 100);
  }

  volumePct(): number {
    return Math.round(this.sound.volume() * 100);
  }

  soundForType(eventType: string): string {
    return this.sound.byType()[eventType] ?? INHERIT;
  }

  /** Empty means this event type inherits the tenant default toast duration. */
  toastForType(eventType: string): string {
    const seconds = this.sound.toastByType()[eventType];
    return seconds == null ? '' : String(seconds);
  }

  /** Persist the tenant default detection-toast duration (admin only). */
  saveDefaultToast(event: Event): void {
    const input = event.target as HTMLInputElement;
    const seconds = this.readToastSeconds(input.value);
    if (seconds == null) {
      input.value = String(this.sound.toastSeconds());
      this.toastr.error(this.translate.instant('SETTINGS.TOAST_INVALID'));
      return;
    }
    if (seconds === this.sound.toastSeconds()) return;
    this.persist({ toast_seconds: seconds });
  }

  /** Persist a per-event toast override; an empty value clears it. */
  saveTypeToast(eventType: string, event: Event): void {
    const input = event.target as HTMLInputElement;
    const raw = input.value.trim();
    if (!raw) {
      if (this.sound.toastByType()[eventType] == null) return;
      this.persist({ toast_by_type: { [eventType]: null } });
      return;
    }
    const seconds = this.readToastSeconds(raw);
    if (seconds == null) {
      input.value = this.toastForType(eventType);
      this.toastr.error(this.translate.instant('SETTINGS.TOAST_INVALID'));
      return;
    }
    if (this.sound.toastByType()[eventType] === seconds) return;
    this.persist({ toast_by_type: { [eventType]: seconds } });
  }

  private readToastSeconds(raw: string): number | null {
    const seconds = Number(raw);
    if (!Number.isInteger(seconds)) return null;
    if (seconds < this.toastMin || seconds > this.toastMax) return null;
    return seconds;
  }

  /** Persist the tenant default sound to the registry (admin only). */
  saveDefaultSound(id: string): void {
    this.persist({ default_sound: id });
  }

  /** Persist a per-event-type override; INHERIT clears it (falls back to default). */
  saveTypeSound(eventType: string, value: string): void {
    const byType = { [eventType]: value === INHERIT ? null : value };
    this.persist({ by_type: byType });
  }

  /** Upload a custom sound file selected from the hidden <input type=file>. */
  onSoundFileSelected(event: Event): void {
    const input = event.target as HTMLInputElement;
    const file = input.files?.[0];
    input.value = ''; // allow re-selecting the same file
    if (!file || !this.canEditRegistry()) return;
    this.uploadingSound.set(true);
    this.settingService
      .uploadCustomSound(file)
      .pipe(finalize(() => this.uploadingSound.set(false)))
      .subscribe({
        next: (reg) => {
          this.sound.applyRegistry(reg);
          this.toastr.success(this.translate.instant('SETTINGS.SOUND_UPLOADED'));
        },
        error: (err) => {
          this.toastr.error(
            err?.error?.detail || this.translate.instant('SETTINGS.SOUND_UPLOAD_ERROR'),
          );
        },
      });
  }

  deleteCustomSound(id: string): void {
    if (!this.canEditRegistry()) return;
    this.savingRegistry.set(true);
    this.settingService
      .deleteCustomSound(id)
      .pipe(finalize(() => this.savingRegistry.set(false)))
      .subscribe({
        next: (reg) => {
          this.sound.applyRegistry(reg);
          this.toastr.success(this.translate.instant('SETTINGS.SOUND_SAVED'));
        },
        error: () => this.toastr.error(this.translate.instant('SETTINGS.SOUND_SAVE_ERROR')),
      });
  }

  private persist(payload: Parameters<SettingService['updateSoundRegistry']>[0]): void {
    if (!this.canEditRegistry()) return;
    this.savingRegistry.set(true);
    this.settingService
      .updateSoundRegistry(payload)
      .pipe(finalize(() => this.savingRegistry.set(false)))
      .subscribe({
        next: (reg) => {
          this.sound.applyRegistry(reg);
          this.toastr.success(this.translate.instant('SETTINGS.SOUND_SAVED'));
        },
        error: () => {
          this.toastr.error(this.translate.instant('SETTINGS.SOUND_SAVE_ERROR'));
        },
      });
  }
}
