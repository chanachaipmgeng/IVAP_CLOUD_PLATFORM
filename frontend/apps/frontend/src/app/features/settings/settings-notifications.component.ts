import { Component, inject } from '@angular/core';
import { ReactiveFormsModule } from '@angular/forms';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatSlideToggleModule } from '@angular/material/slide-toggle';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { TranslateModule } from '@ngx-translate/core';
import { SettingsPageService } from './settings-page.service';
import { SettingsSectionHeaderComponent } from './settings-section-header.component';
import { IvapFormFieldDirective } from '../../shared/components/ivap-form-field/ivap-form-field.directive';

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
}
