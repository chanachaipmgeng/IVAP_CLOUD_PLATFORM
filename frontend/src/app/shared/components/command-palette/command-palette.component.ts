import {
  ChangeDetectionStrategy,
  Component,
  computed,
  ElementRef,
  EventEmitter,
  HostListener,
  Input,
  OnInit,
  Output,
  ViewChild,
  inject,
  signal, OnChanges,
} from '@angular/core';
import { CommonModule } from '@angular/common';
import { Router } from '@angular/router';
import { FormsModule } from '@angular/forms';
import { MatIconModule } from '@angular/material/icon';
import { TranslateModule } from '@ngx-translate/core';
import { CameraService } from '../../../core/services/camera.service';
import { PipelineService } from '../../../core/services/pipeline.service';
import { LocationService } from '../../../core/services/location.service';
import { TokenService } from '../../../core/services/token.service';

export interface CommandItem {
  id: string;
  /** Translate key OR raw string for label */
  labelKey?: string;
  label?: string;
  /** Translate key for the group header */
  groupKey: string;
  icon: string;
  /** Either a router link or a custom run() handler */
  link?: string | unknown[];
  run?: () => void;
  /** Optional kbd-style hint (e.g. "Ctrl+K") */
  keys?: string;
}

/**
 * Global Cmd+K / Ctrl+K command palette mounted in the tenant layout.
 * Supports keyboard navigation, fuzzy substring search, grouped results,
 * and lazy-loads entity records (cameras / pipelines / locations) when shown.
 */
@Component({
  selector: 'app-command-palette',
  standalone: true,
  imports: [CommonModule, FormsModule, MatIconModule, TranslateModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (open) {
      <div
        class="fixed inset-0 z-[1000] flex items-start justify-center pt-[12vh] px-4"
        style="background: var(--overlay-scrim); backdrop-filter: blur(6px);"
        (click)="close.emit()"
        aria-hidden="true"
      >
        <div
          class="w-full max-w-2xl rounded-2xl overflow-hidden flex flex-col glass-panel-strong neon-border"
          role="dialog"
          aria-modal="true"
          [attr.aria-label]="'CMD.TITLE' | translate"
          style="box-shadow: var(--shadow-modal), var(--glass-highlight);"
          (click)="$event.stopPropagation()"
        >
          <div class="flex items-center gap-2 px-4 py-3 border-b" style="border-color: var(--border-color);">
            <mat-icon style="color: var(--accent-cyan);" aria-hidden="true">search</mat-icon>
            <input
              #search
              type="search"
              class="flex-1 bg-transparent outline-none text-base text-primary"
              [placeholder]="'CMD.PLACEHOLDER' | translate"
              [(ngModel)]="query"
              (keydown)="onKey($event)"
              autocomplete="off"
            />
            <kbd
              class="hidden sm:inline-block text-[10px] px-1.5 py-0.5 rounded border font-mono"
              style="background: var(--bg-input); color: var(--text-muted); border-color: var(--border-color);"
            >Esc</kbd>
          </div>

          <div class="max-h-[60vh] overflow-y-auto" #list>
            @if (filtered().length === 0) {
              <div class="px-4 py-6 text-center text-sm text-muted">
                {{ 'CMD.EMPTY' | translate }}
              </div>
            } @else {
              @for (group of grouped(); track group.key) {
                <div class="px-3 pt-3 pb-1 text-[10px] uppercase tracking-wider font-semibold text-muted">
                  {{ group.key | translate }}
                </div>
                @for (item of group.items; track item.id) {
                  <button
                    type="button"
                    class="flex items-center gap-3 w-full px-3 py-2 text-left transition-colors"
                    [class.is-active]="activeId() === item.id"
                    [attr.aria-selected]="activeId() === item.id"
                    [style.background]="activeId() === item.id ? 'rgba(6, 182, 212, 0.12)' : 'transparent'"
                    (mouseenter)="setActive(item.id)"
                    (click)="select(item)"
                  >
                    <mat-icon class="!text-base" style="color: var(--accent-cyan);" aria-hidden="true">{{ item.icon }}</mat-icon>
                    <span class="text-sm text-primary flex-1 truncate">
                      {{ item.labelKey ? (item.labelKey | translate) : item.label }}
                    </span>
                    @if (item.keys) {
                      <kbd
                        class="text-[10px] px-1.5 py-0.5 rounded border font-mono"
                        style="background: var(--bg-input); color: var(--text-muted); border-color: var(--border-color);"
                      >{{ item.keys }}</kbd>
                    }
                  </button>
                }
              }
            }
          </div>

          <div
            class="px-4 py-2 text-[11px] text-muted border-t flex items-center justify-between"
            style="border-color: var(--border-color);"
          >
            <span>{{ 'CMD.HINT' | translate }}</span>
          </div>
        </div>
      </div>
    }
  `,
})
export class CommandPaletteComponent implements OnInit, OnChanges {
  private router = inject(Router);
  private cameraService = inject(CameraService);
  private pipelineService = inject(PipelineService);
  private locationService = inject(LocationService);
  private tokenService = inject(TokenService);

  @Input() open = false;
  @Output() close = new EventEmitter<void>();
  @ViewChild('search') searchInput?: ElementRef<HTMLInputElement>;

  query = '';
  protected activeId = signal<string>('');

  private staticActions: CommandItem[] = [
    { id: 'nav.dashboard', labelKey: 'NAV.DASHBOARD', groupKey: 'CMD.GROUP_NAV', icon: 'dashboard', link: '/app/dashboard', keys: 'g d' },
    { id: 'nav.cameras', labelKey: 'NAV.CAMERAS', groupKey: 'CMD.GROUP_NAV', icon: 'videocam', link: '/app/cameras', keys: 'g c' },
    { id: 'nav.pipelines', labelKey: 'NAV.PIPELINES', groupKey: 'CMD.GROUP_NAV', icon: 'account_tree', link: '/app/pipelines' },
    { id: 'nav.live', labelKey: 'NAV.LIVE_MONITOR', groupKey: 'CMD.GROUP_NAV', icon: 'live_tv', link: '/app/live' },
    { id: 'nav.events', labelKey: 'NAV.EVENTS', groupKey: 'CMD.GROUP_NAV', icon: 'notifications', link: '/app/events', keys: 'g e' },
    { id: 'nav.video-wall', labelKey: 'NAV.VIDEO_WALL', groupKey: 'CMD.GROUP_NAV', icon: 'grid_view', link: '/app/live/wall' },
    { id: 'nav.playback', labelKey: 'NAV.PLAYBACK', groupKey: 'CMD.GROUP_NAV', icon: 'history', link: '/app/live/playback' },
    { id: 'nav.analytics', labelKey: 'NAV.ANALYTICS', groupKey: 'CMD.GROUP_NAV', icon: 'insights', link: '/app/analytics' },
    { id: 'nav.locations', labelKey: 'NAV.LOCATIONS', groupKey: 'CMD.GROUP_NAV', icon: 'location_on', link: '/app/locations' },
    { id: 'nav.algorithms', labelKey: 'NAV.ALGORITHMS', groupKey: 'CMD.GROUP_NAV', icon: 'psychology', link: '/app/algorithms' },
    { id: 'nav.users', labelKey: 'NAV.USERS', groupKey: 'CMD.GROUP_NAV', icon: 'people', link: '/app/users' },
    { id: 'nav.settings', labelKey: 'NAV.SETTINGS', groupKey: 'CMD.GROUP_NAV', icon: 'settings', link: '/app/settings' },
  ];

  private entitiesLoaded = false;
  private cameraItems = signal<CommandItem[]>([]);
  private pipelineItems = signal<CommandItem[]>([]);
  private locationItems = signal<CommandItem[]>([]);

  protected filtered = computed<CommandItem[]>(() => {
    const q = (this.query || '').trim().toLowerCase();
    const all = [
      ...this.staticActions,
      ...this.cameraItems(),
      ...this.pipelineItems(),
      ...this.locationItems(),
    ];
    if (!q) return all.slice(0, 60);
    return all
      .filter((i) => {
        const text = ((i.label || i.labelKey || '') + ' ' + i.groupKey).toLowerCase();
        return text.includes(q);
      })
      .slice(0, 60);
  });

  protected grouped = computed(() => {
    const map = new Map<string, CommandItem[]>();
    for (const item of this.filtered()) {
      const list = map.get(item.groupKey) ?? [];
      list.push(item);
      map.set(item.groupKey, list);
    }
    return Array.from(map.entries()).map(([key, items]) => ({ key, items }));
  });

  ngOnInit(): void {
    // Watch open input — when opened, focus the search and lazy-load entities.
  }

  ngOnChanges(): void {
    if (this.open) {
      queueMicrotask(() => this.searchInput?.nativeElement?.focus());
      this.activeId.set(this.staticActions[0]?.id ?? '');
      if (!this.entitiesLoaded) this.loadEntities();
    }
  }

  setActive(id: string): void {
    this.activeId.set(id);
  }

  select(item: CommandItem): void {
    this.close.emit();
    if (item.run) {
      item.run();
    } else if (item.link) {
      void this.router.navigate(Array.isArray(item.link) ? item.link : [item.link]);
    }
  }

  onKey(ev: KeyboardEvent): void {
    const items = this.filtered();
    if (!items.length) return;
    const currentIdx = items.findIndex((i) => i.id === this.activeId());
    if (ev.key === 'ArrowDown') {
      ev.preventDefault();
      const next = items[(currentIdx + 1 + items.length) % items.length]!;
      this.activeId.set(next.id);
    } else if (ev.key === 'ArrowUp') {
      ev.preventDefault();
      const prev = items[(currentIdx - 1 + items.length) % items.length]!;
      this.activeId.set(prev.id);
    } else if (ev.key === 'Enter') {
      ev.preventDefault();
      const target = items.find((i) => i.id === this.activeId()) ?? items[0];
      if (target) this.select(target);
    } else if (ev.key === 'Escape') {
      ev.preventDefault();
      this.close.emit();
    }
  }

  @HostListener('document:keydown.escape')
  onEscape(): void {
    if (this.open) this.close.emit();
  }

  private loadEntities(): void {
    const companyId = this.tokenService.getCompanyId() ?? undefined;
    this.entitiesLoaded = true;

    this.cameraService.list(companyId).subscribe({
      next: (rows) => {
        this.cameraItems.set(
          rows.slice(0, 30).map((r) => ({
            id: `cam.${r.id}`,
            label: r.name,
            groupKey: 'CMD.GROUP_CAMERAS',
            icon: 'videocam',
            link: ['/app/cameras'],
          })),
        );
      },
      error: () => { /* ignore — palette stays usable */ },
    });
    this.pipelineService.list().subscribe({
      next: (rows) => {
        this.pipelineItems.set(
          rows.slice(0, 30).map((p) => ({
            id: `pipe.${p.id}`,
            label: `${p.camera_name ?? 'Camera'} → ${p.model_name ?? p.model_type ?? 'Model'}`,
            groupKey: 'CMD.GROUP_PIPELINES',
            icon: 'account_tree',
            link: p.status === 'running' ? ['/app/live', p.id] : ['/app/pipelines'],
          })),
        );
      },
      error: () => { /* ignore */ },
    });
    this.locationService.list(companyId).subscribe({
      next: (rows) => {
        this.locationItems.set(
          rows.slice(0, 30).map((l) => ({
            id: `loc.${l.id}`,
            label: l.name,
            groupKey: 'CMD.GROUP_LOCATIONS',
            icon: 'location_on',
            link: ['/app/locations'],
          })),
        );
      },
      error: () => { /* ignore */ },
    });
  }
}
