import {
  Component,
  DestroyRef,
  OnInit,
  inject,
} from '@angular/core';
import { RouterLink } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatTooltipModule } from '@angular/material/tooltip';
import { TranslateModule } from '@ngx-translate/core';

import { AuthService } from '@app/core/services/auth.service';
import { resolveApiMediaUrl } from '@app/core/utils/api-media-url';
import { WallSlotPlayerComponent } from '@app/shared/components/wall-slot-player/wall-slot-player.component';
import { CgMapComponent } from './components/cg-map/cg-map.component';
import { CgLiveAlert, CgMapCamera, CgMode } from './models/command-center.models';
import { CommandCenterStore } from './stores/command-center.store';

@Component({
  selector: 'app-command-center',
  standalone: true,
  imports: [
    TranslateModule,
    MatIconModule,
    MatButtonModule,
    MatTooltipModule,
    RouterLink,
    CgMapComponent,
    WallSlotPlayerComponent,
  ],
  templateUrl: './command-center.component.html',
  styleUrl: './command-center.component.scss',
  host: { class: 'ivap-section-page ivap-section-page--stream block' },
})
export class CommandCenterComponent implements OnInit {
  readonly store = inject(CommandCenterStore);
  private readonly destroyRef = inject(DestroyRef);
  private readonly auth = inject(AuthService);

  readonly modes: { id: CgMode; labelKey: string; subKey: string; icon: string }[] = [
    {
      id: 'normal',
      labelKey: 'COMMAND_CENTER.MODE_NORMAL',
      subKey: 'COMMAND_CENTER.MODE_NORMAL_SUB',
      icon: 'visibility',
    },
    {
      id: 'incident',
      labelKey: 'COMMAND_CENTER.MODE_INCIDENT',
      subKey: 'COMMAND_CENTER.MODE_INCIDENT_SUB',
      icon: 'bolt',
    },
  ];

  readonly severityFilters: { id: 'all' | 'critical' | 'warning' | 'info'; labelKey: string }[] = [
    { id: 'all', labelKey: 'COMMAND_CENTER.FILTER_ALL' },
    { id: 'critical', labelKey: 'COMMAND_CENTER.RISK_CRITICAL' },
    { id: 'warning', labelKey: 'COMMAND_CENTER.RISK_WARNING' },
    { id: 'info', labelKey: 'COMMAND_CENTER.FILTER_INFO' },
  ];

  operatorName = 'Operator';

  ngOnInit(): void {
    this.auth.getMe().subscribe({
      next: (u) => {
        this.operatorName = u.full_name || u.email || 'Operator';
      },
    });
    this.store.init();
    this.destroyRef.onDestroy(() => this.store.destroy());
  }

  setMode(mode: CgMode): void {
    this.store.setMode(mode);
  }

  mediaUrl(url: string | null | undefined): string | null {
    return resolveApiMediaUrl(url);
  }

  severityIcon(severity: CgLiveAlert['severity']): string {
    if (severity === 'critical') return 'error';
    if (severity === 'warning') return 'warning';
    return 'info';
  }

  liveThumbCameras(): CgMapCamera[] {
    const cams = this.store.mapCameras();
    const running = cams.filter((c) => c.pipelineStatus === 'running').slice(0, 4);
    if (running.length >= 4) return running;
    const rest = cams.filter((c) => !running.some((r) => r.id === c.id));
    return [...running, ...rest].slice(0, 8);
  }

  footerModeKey(): string {
    return this.store.mode() === 'incident'
      ? 'COMMAND_CENTER.FOOTER_INCIDENT'
      : 'COMMAND_CENTER.FOOTER_NORMAL';
  }
}
