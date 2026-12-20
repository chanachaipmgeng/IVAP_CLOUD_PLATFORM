import { Component } from '@angular/core';
import { RouterLink, RouterLinkActive } from '@angular/router';
import { MatIconModule } from '@angular/material/icon';
import { TranslateModule } from '@ngx-translate/core';

export interface AiStudioNavItem {
  segment: string;
  icon: string;
  labelKey: string;
}

@Component({
  selector: 'app-ai-studio-nav',
  standalone: true,
  imports: [RouterLink, RouterLinkActive, MatIconModule, TranslateModule],
  templateUrl: './ai-studio-nav.component.html',
})
export class AiStudioNavComponent {
  readonly items: AiStudioNavItem[] = [
    { segment: 'playground', icon: 'science', labelKey: 'NAV.AI_STUDIO_PLAYGROUND' },
    { segment: 'datasets', icon: 'folder_open', labelKey: 'NAV.AI_STUDIO_DATASETS' },
    { segment: 'training', icon: 'model_training', labelKey: 'NAV.AI_STUDIO_TRAINING' },
    { segment: 'compare', icon: 'compare_arrows', labelKey: 'NAV.AI_STUDIO_COMPARE' },
    { segment: 'drift-alerts', icon: 'trending_down', labelKey: 'NAV.DRIFT_ALERTS' },
  ];
}
