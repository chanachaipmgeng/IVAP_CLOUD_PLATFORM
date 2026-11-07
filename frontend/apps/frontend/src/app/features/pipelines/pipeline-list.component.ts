import { Component } from '@angular/core';
import { SlicePipe } from '@angular/common';
import { RouterLink } from '@angular/router';
import { MatTableModule } from '@angular/material/table';
import { MatSortModule } from '@angular/material/sort';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatChipsModule } from '@angular/material/chips';
import { MatTooltipModule } from '@angular/material/tooltip';
import { TranslateModule } from '@ngx-translate/core';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatButtonToggleModule } from '@angular/material/button-toggle';
import { MatMenuModule } from '@angular/material/menu';
import { MatSelectModule } from '@angular/material/select';
import { MatCheckboxModule } from '@angular/material/checkbox';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { AppBadgeComponent } from '@app/shared/components/app-badge/app-badge.component';
import { SkeletonLoaderComponent } from '@app/shared/components/skeleton-loader/skeleton-loader.component';
import { EmptyStateComponent } from '@app/shared/components/empty-state/empty-state.component';
import { DataTableToolbarComponent } from '@app/shared/components/data-table-toolbar/data-table-toolbar.component';
import { PingIndicatorComponent } from '@app/shared/components/ping-indicator/ping-indicator.component';
import { PipelineGridLiveThumbComponent } from './pipeline-grid-live-thumb.component';
import { SavedViewsBarComponent } from '@app/shared/components/saved-views-bar/saved-views-bar.component';
import { ViewToggleComponent } from '@app/shared/components/view-toggle/view-toggle.component';
import { IvapPaginatorComponent } from '@app/shared/components/ivap-paginator/ivap-paginator.component';
import { IvapFormFieldDirective } from '@app/shared/components/ivap-form-field/ivap-form-field.directive';
import { SetupChecklistComponent } from '@app/shared/components/setup-checklist/setup-checklist.component';
import { PageHeaderComponent } from '@app/shared/components/page-header/page-header.component';
import { KpiGridComponent } from '@app/shared/components/kpi-grid/kpi-grid.component';
import { StatisticsCardComponent } from '@app/shared/components/statistics-card/statistics-card.component';
import { PipelineListKpiComponent } from './pipeline-list-kpi.component';
import { PipelineListFacade } from './pipeline-list.facade';

/**
 * Pipelines list container — template wiring only.
 * State + actions live in {@link PipelineListFacade}; KPI strip is presentational.
 */
@Component({
  selector: 'app-pipeline-list',
  standalone: true,
  host: {
    class: 'ivap-m3-native block',
  },
  imports: [
    SlicePipe,
    RouterLink,
    MatTableModule,
    MatButtonModule,
    MatIconModule,
    MatChipsModule,
    MatTooltipModule,
    MatSortModule,
    MatFormFieldModule,
    MatInputModule,
    MatButtonToggleModule,
    MatMenuModule,
    MatSelectModule,
    MatCheckboxModule,
    MatProgressSpinnerModule,
    TranslateModule,
    MatProgressBarModule,
    AppBadgeComponent,
    SkeletonLoaderComponent,
    EmptyStateComponent,
    DataTableToolbarComponent,
    PingIndicatorComponent,
    PipelineGridLiveThumbComponent,
    SavedViewsBarComponent,
    ViewToggleComponent,
    IvapPaginatorComponent,
    MatFormFieldModule,
    IvapFormFieldDirective,
    SetupChecklistComponent,
    PageHeaderComponent,
    KpiGridComponent,
    StatisticsCardComponent,
    PipelineListKpiComponent,
  ],
  templateUrl: './pipeline-list.component.html',
})
export class PipelineListComponent extends PipelineListFacade {}
