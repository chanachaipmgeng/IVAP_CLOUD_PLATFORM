import { DatePipe } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  input,
  output,
} from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatSelectModule } from '@angular/material/select';
import { TranslateModule } from '@ngx-translate/core';

import { DateRangeFilterProfile } from '../../../core/config/date-range-filter.config';
import { CameraResponse, PipelineResponse } from '../../../core/models';
import { DateRangePreset } from '../../../core/utils/date-range';
import {
  DateRangeFilterChange,
  DateRangeFilterComponent,
} from '../date-range-filter/date-range-filter.component';
import { IvapFormFieldDirective } from '../ivap-form-field/ivap-form-field.directive';

@Component({
  selector: 'app-ivap-chart-scope-filter-panel',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    DatePipe,
    TranslateModule,
    MatButtonModule,
    MatFormFieldModule,
    MatSelectModule,
    IvapFormFieldDirective,
    DateRangeFilterComponent,
  ],
  templateUrl: './ivap-chart-scope-filter-panel.component.html',
  styleUrl: './ivap-chart-scope-filter-panel.component.scss',
})
export class IvapChartScopeFilterPanelComponent {
  readonly dateProfile = input.required<DateRangeFilterProfile>();
  readonly datePreset = input<DateRangePreset>('7');
  readonly dateStart = input<Date | null>(null);
  readonly dateEnd = input<Date | null>(null);
  readonly dateHintKey = input('COMMON.DATE_RANGE_HINT');
  readonly dateHintParams = input<Record<string, string | number> | null>(null);
  readonly compactDateRange = input(false);

  readonly showMetaRow = input(true);
  readonly lastUpdatedAt = input<Date | null>(null);
  readonly updatedAtKey = input('DASHBOARD.LAST_UPDATE');
  readonly showClearScope = input(true);
  readonly clearScopeKey = input('DASHBOARD.FILTER_CLEAR');

  readonly showScopeFilters = input(true);
  readonly scopeLoading = input(false);
  readonly showCameraFilter = input(true);
  readonly showPipelineFilter = input(true);
  readonly cameras = input<CameraResponse[]>([]);
  readonly pipelines = input<PipelineResponse[]>([]);
  readonly cameraId = input('');
  readonly pipelineId = input('');

  readonly cameraLabelKey = input('DASHBOARD.FILTER_CAMERA');
  readonly pipelineLabelKey = input('DASHBOARD.FILTER_PIPELINE');
  readonly allCamerasKey = input('DASHBOARD.FILTER_ALL_CAMERAS');
  readonly allPipelinesKey = input('DASHBOARD.FILTER_ALL_PIPELINES');

  readonly dateRangeChange = output<DateRangeFilterChange>();
  readonly cameraChange = output<string>();
  readonly pipelineChange = output<string>();
  readonly clearScope = output<void>();

  readonly hasScopeFilters = computed(
    () => !!(this.cameraId() || this.pipelineId()),
  );

  pipelineOptionLabel(pipe: PipelineResponse): string {
    const cam = pipe.camera_name?.trim();
    const model = pipe.model_name?.trim() || pipe.model_type?.trim() || 'AI';
    return cam ? `${cam} → ${model}` : model;
  }
}
