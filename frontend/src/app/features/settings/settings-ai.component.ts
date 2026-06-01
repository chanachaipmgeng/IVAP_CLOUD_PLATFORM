import { Component, inject } from '@angular/core';
import { ReactiveFormsModule } from '@angular/forms';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { TranslateModule } from '@ngx-translate/core';
import { SettingsPageService } from './settings-page.service';
import { SettingsSectionHeaderComponent } from './settings-section-header.component';

@Component({
  selector: 'app-settings-ai',
  standalone: true,
  imports: [
    ReactiveFormsModule,
    MatFormFieldModule,
    MatInputModule,
    MatButtonModule,
    MatIconModule,
    TranslateModule,
    SettingsSectionHeaderComponent,
  ],
  templateUrl: './settings-ai.component.html',
})
export class SettingsAiComponent {
  readonly page = inject(SettingsPageService);
}
