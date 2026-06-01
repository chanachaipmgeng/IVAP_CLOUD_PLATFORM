import { Component, OnInit, inject } from '@angular/core';
import { RouterOutlet } from '@angular/router';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { TranslateModule } from '@ngx-translate/core';
import { CanComponentDeactivate } from '../../core/guards/unsaved-changes.guard';
import { SettingsPageService } from './settings-page.service';
import { SettingsNavComponent } from './settings-nav.component';

@Component({
  selector: 'app-settings-layout',
  standalone: true,
  imports: [RouterOutlet, MatProgressBarModule, TranslateModule, SettingsNavComponent],
  templateUrl: './settings-layout.component.html',
  styleUrl: './settings-layout.component.scss',
})
export class SettingsLayoutComponent implements OnInit, CanComponentDeactivate {
  readonly page = inject(SettingsPageService);

  ngOnInit(): void {
    this.page.ensureInitialized();
  }

  canDeactivate(): boolean {
    return this.page.canDeactivate();
  }
}
