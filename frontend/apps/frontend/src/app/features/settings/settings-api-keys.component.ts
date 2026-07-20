import { Component, inject } from '@angular/core';
import { ReactiveFormsModule } from '@angular/forms';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatTableModule } from '@angular/material/table';
import { MatChipsModule } from '@angular/material/chips';
import { MatTooltipModule } from '@angular/material/tooltip';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { DatePipe } from '@angular/common';
import { TranslateModule } from '@ngx-translate/core';
import { SettingsPageService } from './settings-page.service';
import { SettingsSectionHeaderComponent } from '@app/shared/components/settings-section-header/settings-section-header.component';
import { IvapFormFieldDirective } from '@app/shared/components/ivap-form-field/ivap-form-field.directive';

@Component({
  selector: 'app-settings-api-keys',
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
    MatTableModule,
    MatChipsModule,
    MatTooltipModule,
    MatProgressBarModule,
    DatePipe,
    TranslateModule,
    SettingsSectionHeaderComponent,
    IvapFormFieldDirective,
  ],
  templateUrl: './settings-api-keys.component.html',
})
export class SettingsApiKeysComponent {
  readonly page = inject(SettingsPageService);
}
