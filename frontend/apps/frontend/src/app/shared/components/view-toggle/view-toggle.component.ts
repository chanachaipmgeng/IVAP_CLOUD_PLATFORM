import { ChangeDetectionStrategy, Component, computed, input, output } from '@angular/core';
import { MatButtonToggleChange, MatButtonToggleModule } from '@angular/material/button-toggle';
import { MatIconModule } from '@angular/material/icon';
import { MatTooltipModule } from '@angular/material/tooltip';
import { TranslateModule } from '@ngx-translate/core';
import type { ViewToggleOption } from './view-toggle.model';

/**
 * Standard segmented control for list pages (icon grid/table, text filters, video-wall layout).
 * Styling: `ivap-toggle-group` + `ivap-toggle-group--icon` when every option has an `icon`.
 */
@Component({
  selector: 'app-view-toggle',
  standalone: true,
  imports: [MatButtonToggleModule, MatIconModule, MatTooltipModule, TranslateModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <mat-button-toggle-group
      class="ivap-toggle-group shrink-0"
      [class.ivap-toggle-group--icon]="iconOnly()"
      [value]="value()"
      (change)="onChange($event)"
      [attr.aria-label]="groupLabelKey() | translate"
      [disabled]="disabled()"
    >
      @for (opt of options(); track opt.value) {
        <mat-button-toggle
          [value]="opt.value"
          [matTooltip]="opt.labelKey | translate"
          [attr.aria-label]="opt.labelKey | translate"
          [class]="iconOnly() ? '' : textToggleClass()"
        >
          @if (opt.icon) {
            <mat-icon aria-hidden="true">{{ opt.icon }}</mat-icon>
          } @else {
            {{ opt.labelKey | translate }}
          }
        </mat-button-toggle>
      }
    </mat-button-toggle-group>
  `,
})
export class ViewToggleComponent {
  value = input.required<string>();
  options = input.required<readonly ViewToggleOption[]>();
  groupLabelKey = input('COMMON.VIEW');
  disabled = input(false);
  /** Applied to each segment when not icon-only (text toggles). */
  textToggleClass = input('!px-3 !text-sm');

  valueChange = output<string>();

  readonly iconOnly = computed(
    () => this.options().length > 0 && this.options().every((o) => Boolean(o.icon)),
  );

  onChange(ev: MatButtonToggleChange): void {
    const next = ev.value;
    if (next != null && next !== '') {
      this.valueChange.emit(String(next));
    }
  }
}
