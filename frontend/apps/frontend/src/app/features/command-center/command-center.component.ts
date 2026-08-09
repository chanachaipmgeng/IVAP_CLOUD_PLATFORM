import {
  Component,
  DestroyRef,
  OnInit,
  computed,
  inject,
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { NavigationEnd, Router, RouterLink, RouterOutlet } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatTooltipModule } from '@angular/material/tooltip';
import { TranslateModule } from '@ngx-translate/core';
import { filter, map, startWith } from 'rxjs/operators';

import { AuthService } from '@app/core/services/auth.service';
import { CgMode } from './models/command-center.models';
import { CommandCenterStore } from './stores/command-center.store';

export type CgWorkspace = 'map' | 'wall';

@Component({
  selector: 'app-command-center',
  standalone: true,
  imports: [
    TranslateModule,
    MatIconModule,
    MatButtonModule,
    MatTooltipModule,
    RouterLink,
    RouterOutlet,
  ],
  templateUrl: './command-center.component.html',
  styleUrl: './command-center.component.scss',
  host: { class: 'ivap-section-page ivap-section-page--stream block' },
})
export class CommandCenterComponent implements OnInit {
  readonly store = inject(CommandCenterStore);
  private readonly destroyRef = inject(DestroyRef);
  private readonly auth = inject(AuthService);
  private readonly router = inject(Router);

  private readonly urlPath = toSignal(
    this.router.events.pipe(
      filter((e): e is NavigationEnd => e instanceof NavigationEnd),
      map(() => this.router.url),
      startWith(this.router.url),
    ),
    { initialValue: this.router.url },
  );

  readonly workspace = computed<CgWorkspace>(() =>
    (this.urlPath() ?? '').includes('/command-center/wall') ? 'wall' : 'map',
  );

  readonly workspaces: {
    id: CgWorkspace;
    labelKey: string;
    subKey: string;
    icon: string;
    link: string;
  }[] = [
    {
      id: 'map',
      labelKey: 'COMMAND_CENTER.VIEW_MAP',
      subKey: 'COMMAND_CENTER.VIEW_MAP_SUB',
      icon: 'map',
      link: '/app/command-center/map',
    },
    {
      id: 'wall',
      labelKey: 'COMMAND_CENTER.VIEW_WALL',
      subKey: 'COMMAND_CENTER.VIEW_WALL_SUB',
      icon: 'grid_view',
      link: '/app/command-center/wall',
    },
  ];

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

  footerModeKey(): string {
    if (this.workspace() === 'wall') {
      return 'COMMAND_CENTER.FOOTER_WALL';
    }
    return this.store.mode() === 'incident'
      ? 'COMMAND_CENTER.FOOTER_INCIDENT'
      : 'COMMAND_CENTER.FOOTER_NORMAL';
  }
}
