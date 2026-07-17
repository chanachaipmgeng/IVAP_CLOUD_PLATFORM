import { ChangeDetectionStrategy, Component, input } from '@angular/core';
import { MatIconModule } from '@angular/material/icon';

export type IvapChartPanelBadgeTone = 'cyan' | 'orange' | 'purple' | 'green' | 'red' | 'blue';

@Component({
  selector: 'app-ivap-chart-panel',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [MatIconModule],
  template: `
    <div
      class="ivap-chart-panel ivap-panel rounded-xl p-5 min-w-0"
      [class.ivap-chart-panel--flex]="pairLayout()"
    >
      <div class="flex items-start justify-between gap-3 mb-4 shrink-0">
        <div class="min-w-0">
          <h3 class="text-sm font-semibold m-0" style="color: var(--text-primary);">{{ title() }}</h3>
          @if (subtitle()) {
            <p class="text-xs m-0 mt-1" style="color: var(--text-muted);">{{ subtitle() }}</p>
          }
        </div>
        @if (badgeIcon() && badgeLabel()) {
          <div class="flex items-center gap-2 shrink-0">
            <div class="ivap-chart-panel__badge" [attr.data-tone]="badgeTone()">
              <mat-icon class="!text-xs !w-3 !h-3">{{ badgeIcon() }}</mat-icon>
              {{ badgeLabel() }}
            </div>
            <ng-content select="[chartPanelActions]" />
          </div>
        } @else {
          <ng-content select="[chartPanelActions]" />
        }
      </div>
      <ng-content />
    </div>
  `,
  styles: [
    `
      .ivap-chart-panel--flex {
        display: flex;
        flex-direction: column;
        min-height: 18rem;
      }

      .ivap-chart-panel__badge {
        display: inline-flex;
        align-items: center;
        gap: 0.25rem;
        padding: 0.25rem 0.5rem;
        border-radius: 0.375rem;
        font-size: 10px;
        font-weight: 500;
        line-height: 1;
      }

      .ivap-chart-panel__badge[data-tone='cyan'] {
        background: rgba(6, 182, 212, 0.12);
        color: var(--accent-cyan);
      }

      .ivap-chart-panel__badge[data-tone='orange'] {
        background: rgba(245, 158, 11, 0.12);
        color: var(--accent-orange);
      }

      .ivap-chart-panel__badge[data-tone='purple'] {
        background: rgba(139, 92, 246, 0.12);
        color: var(--accent-purple);
      }

      .ivap-chart-panel__badge[data-tone='green'] {
        background: rgba(16, 185, 129, 0.12);
        color: var(--accent-green);
      }

      .ivap-chart-panel__badge[data-tone='red'] {
        background: rgba(239, 68, 68, 0.12);
        color: var(--accent-red);
      }

      .ivap-chart-panel__badge[data-tone='blue'] {
        background: rgba(59, 130, 246, 0.12);
        color: var(--accent-blue);
      }
    `,
  ],
})
export class IvapChartPanelComponent {
  readonly title = input.required<string>();
  readonly subtitle = input<string | undefined>(undefined);
  readonly badgeIcon = input<string | undefined>(undefined);
  readonly badgeLabel = input<string | undefined>(undefined);
  readonly badgeTone = input<IvapChartPanelBadgeTone>('cyan');
  /** Flex column layout for paired chart panels (donut/bar pairs). */
  readonly pairLayout = input(false);
}
