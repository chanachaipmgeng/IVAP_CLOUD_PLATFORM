import { Component, OnInit, inject } from '@angular/core';
import { RouterOutlet } from '@angular/router';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { TranslateModule } from '@ngx-translate/core';
import { CanComponentDeactivate } from '../../core/guards/unsaved-changes.guard';
import { SettingsPageService } from './settings-page.service';
import { PageHeaderComponent } from '../../shared/components/page-header/page-header.component';
import { SettingsNavComponent } from './settings-nav.component';

@Component({
  selector: 'app-settings-layout',
  standalone: true,
  imports: [RouterOutlet, MatProgressBarModule, TranslateModule, PageHeaderComponent, SettingsNavComponent],
  templateUrl: './settings-layout.component.html',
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
