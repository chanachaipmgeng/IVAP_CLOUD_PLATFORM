import {
  ChangeDetectionStrategy,
  Component,
  EventEmitter,
  Input,
  OnChanges,
  OnInit,
  Output,
  SimpleChanges,
  inject,
} from '@angular/core';
import { FormBuilder, ReactiveFormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatButtonToggleModule } from '@angular/material/button-toggle';
import { MatDatepickerModule } from '@angular/material/datepicker';
import { MatFormFieldModule } from '@angular/material/form-field';
import { IvapFormFieldDirective } from '../ivap-form-field/ivap-form-field.directive';
import { MatIconModule } from '@angular/material/icon';
import { TranslateModule } from '@ngx-translate/core';
import { debounceTime, distinctUntilChanged } from 'rxjs/operators';

import { DateRangeFilterProfile, STANDARD_DATE_RANGE_PROFILE } from '../../../core/config/date-range-filter.config';
import {
  DateRangePreset,
  boundsToIsoQuery,
  inclusiveEndDate,
  resolveActiveBounds,
  resolvePresetBounds,
} from '../../../core/utils/date-range';

export interface DateRangeFilterChange {
  preset: DateRangePreset;
  startDate: Date | null;
  endDate: Date | null;
  bounds: ReturnType<typeof resolveActiveBounds>;
  startISO?: string;
  endISO?: string;
}

@Component({
  selector: 'app-date-range-filter',
  standalone: true,
  imports: [
    ReactiveFormsModule,
    MatButtonToggleModule,
    MatFormFieldModule,
    IvapFormFieldDirective,
    MatDatepickerModule,
    MatButtonModule,
    MatIconModule,
    TranslateModule,
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './date-range-filter.component.html',
  styleUrl: './date-range-filter.component.scss',
})
export class DateRangeFilterComponent implements OnInit, OnChanges {
  private fb = inject(FormBuilder);

  @Input() preset: DateRangePreset = 'all';
  @Input() startDate: Date | null = null;
  @Input() endDate: Date | null = null;
  /** Standard IVAP preset bar; override `defaultPreset` per page via profile constants. */
  @Input() profile: DateRangeFilterProfile = STANDARD_DATE_RANGE_PROFILE;
  @Input() hintKey = 'COMMON.DATE_RANGE_HINT';
  /** Optional ngx-translate interpolation params for `hintKey`. */
  @Input() hintParams: Record<string, string | number> | null = null;
  @Input() compact = false;

  @Output() rangeChange = new EventEmitter<DateRangeFilterChange>();

  readonly form = this.fb.group({
    preset: ['all' as DateRangePreset],
    startDate: [null as Date | null],
    endDate: [null as Date | null],
  });

  get isCustom(): boolean {
    return this.form.value.preset === 'custom';
  }

  get showAllPreset(): boolean {
    return this.profile.showAllPreset;
  }

  get show24hPreset(): boolean {
    return this.profile.show24hPreset;
  }

  get show90Preset(): boolean {
    return this.profile.show90Preset;
  }

  get showThisMonthPreset(): boolean {
    return this.profile.showThisMonthPreset;
  }

  get showLastMonthPreset(): boolean {
    return this.profile.showLastMonthPreset;
  }

  get defaultPreset(): DateRangePreset {
    return this.profile.defaultPreset;
  }

  get hasActiveRange(): boolean {
    return this.form.value.preset !== this.defaultPreset;
  }

  ngOnInit(): void {
    this.patchFromInputs(false);
    this.form.valueChanges
      .pipe(
        debounceTime(150),
        distinctUntilChanged(
          (a, b) =>
            a.preset === b.preset &&
            a.startDate?.toDateString() === b.startDate?.toDateString() &&
            a.endDate?.toDateString() === b.endDate?.toDateString(),
        ),
      )
      .subscribe(() => this.emitCurrent());
  }

  ngOnChanges(changes: SimpleChanges): void {
    if (changes['preset'] || changes['startDate'] || changes['endDate'] || changes['profile']) {
      this.patchFromInputs(false);
    }
  }

  onPresetChange(preset: DateRangePreset): void {
    this.form.patchValue({ preset });
    if (preset !== 'custom' && preset !== 'all') {
      const b = resolvePresetBounds(preset);
      if (b) {
        this.form.patchValue(
          { startDate: b.start, endDate: inclusiveEndDate(b) },
          { emitEvent: false },
        );
      }
    }
    if (preset === 'all') {
      this.form.patchValue({ startDate: null, endDate: null }, { emitEvent: false });
    }
    this.emitCurrent();
  }

  clearRange(): void {
    this.onPresetChange(this.defaultPreset);
  }

  private patchFromInputs(emit: boolean): void {
    this.form.patchValue(
      {
        preset: this.preset,
        startDate: this.startDate,
        endDate: this.endDate,
      },
      { emitEvent: emit },
    );
  }

  private emitCurrent(): void {
    const preset = (this.form.value.preset ?? 'all') as DateRangePreset;
    const startDate = this.form.value.startDate ?? null;
    const endDate = this.form.value.endDate ?? null;
    const bounds = resolveActiveBounds(preset, startDate, endDate);
    const iso = bounds ? boundsToIsoQuery(bounds) : null;
    this.rangeChange.emit({
      preset,
      startDate,
      endDate,
      bounds,
      startISO: iso?.start_date,
      endISO: iso?.end_date,
    });
  }
}
