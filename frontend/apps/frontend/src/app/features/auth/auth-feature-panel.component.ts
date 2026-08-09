import { Component, OnDestroy, OnInit, signal } from '@angular/core';
import { MatIconModule } from '@angular/material/icon';
import { TranslateModule } from '@ngx-translate/core';

export interface AuthFeatureItem {
  icon: string;
  color: 'cyan' | 'purple' | 'green' | 'amber';
  titleKey: string;
  subKey: string;
}

@Component({
  selector: 'app-auth-feature-panel',
  standalone: true,
  host: {
    class: 'ivap-m3-native block',
  },
  imports: [MatIconModule, TranslateModule],
  templateUrl: './auth-feature-panel.component.html',
  styleUrls: ['./auth-shell.scss', './auth-feature-panel.component.scss'],
})
export class AuthFeaturePanelComponent implements OnInit, OnDestroy {
  readonly features: AuthFeatureItem[] = [
    {
      icon: 'map',
      color: 'cyan',
      titleKey: 'AUTH.FEATURE_LIVE_TITLE',
      subKey: 'AUTH.FEATURE_LIVE_SUB',
    },
    {
      icon: 'hub',
      color: 'purple',
      titleKey: 'AUTH.FEATURE_PIPELINE_TITLE',
      subKey: 'AUTH.FEATURE_PIPELINE_SUB',
    },
    {
      icon: 'model_training',
      color: 'amber',
      titleKey: 'AUTH.FEATURE_STUDIO_TITLE',
      subKey: 'AUTH.FEATURE_STUDIO_SUB',
    },
    {
      icon: 'face',
      color: 'green',
      titleKey: 'AUTH.FEATURE_FACE_TITLE',
      subKey: 'AUTH.FEATURE_FACE_SUB',
    },
    {
      icon: 'notifications_active',
      color: 'cyan',
      titleKey: 'AUTH.FEATURE_ALERT_TITLE',
      subKey: 'AUTH.FEATURE_ALERT_SUB',
    },
    {
      icon: 'video_library',
      color: 'purple',
      titleKey: 'AUTH.FEATURE_PLAYBACK_TITLE',
      subKey: 'AUTH.FEATURE_PLAYBACK_SUB',
    },
  ];

  activeIndex = signal(0);
  private rotateTimer: ReturnType<typeof setInterval> | null = null;

  ngOnInit(): void {
    this.startTimer();
  }

  ngOnDestroy(): void {
    if (this.rotateTimer) clearInterval(this.rotateTimer);
  }

  setActive(index: number): void {
    this.activeIndex.set(index);
    // Restart the cadence so the active item's progress bar stays in sync.
    this.startTimer();
  }

  private startTimer(): void {
    if (this.rotateTimer) clearInterval(this.rotateTimer);
    this.rotateTimer = setInterval(() => {
      this.activeIndex.update((i) => (i + 1) % this.features.length);
    }, 4500);
  }

  iconColor(color: AuthFeatureItem['color']): string {
    const map: Record<AuthFeatureItem['color'], string> = {
      cyan: 'var(--accent-cyan)',
      purple: 'var(--accent-purple)',
      green: 'var(--accent-green)',
      amber: '#f59e0b',
    };
    return map[color];
  }
}
