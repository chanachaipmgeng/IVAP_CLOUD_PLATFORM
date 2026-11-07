import { Component } from '@angular/core';
import { ReactiveFormsModule } from '@angular/forms';
import { DatePipe, DecimalPipe, SlicePipe } from '@angular/common';
import { ScrollingModule } from '@angular/cdk/scrolling';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatMenuModule } from '@angular/material/menu';
import { MatButtonToggleModule } from '@angular/material/button-toggle';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatSelectModule } from '@angular/material/select';
import { MatInputModule } from '@angular/material/input';
import { MatCheckboxModule } from '@angular/material/checkbox';
import { MatSlideToggleModule } from '@angular/material/slide-toggle';
import { MatTooltipModule } from '@angular/material/tooltip';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { TranslateModule } from '@ngx-translate/core';
import { DataTableToolbarComponent } from '@app/shared/components/data-table-toolbar/data-table-toolbar.component';
import { SkeletonLoaderComponent } from '@app/shared/components/skeleton-loader/skeleton-loader.component';
import { EmptyStateComponent } from '@app/shared/components/empty-state/empty-state.component';
import { AppBadgeComponent } from '@app/shared/components/app-badge/app-badge.component';
import { DateRangeFilterComponent } from '@app/shared/components/date-range-filter/date-range-filter.component';
import { IvapPaginatorComponent } from '@app/shared/components/ivap-paginator/ivap-paginator.component';
import { IvapFormFieldDirective } from '@app/shared/components/ivap-form-field/ivap-form-field.directive';
import { PageHeaderComponent } from '@app/shared/components/page-header/page-header.component';
import { ViewToggleComponent } from '@app/shared/components/view-toggle/view-toggle.component';
import { EventListKpiComponent } from './event-list-kpi.component';
import { EventListFacade } from './event-list.facade';

/**
 * Events list container — template wiring only.
 * State + actions live in {@link EventListFacade}; KPI strip is presentational.
 */
@Component({
  selector: 'app-event-list',
  standalone: true,
  host: {
    class: 'ivap-m3-native block',
  },
  imports: [
    ScrollingModule,
    MatButtonModule,
    MatIconModule,
    MatMenuModule,
    MatButtonToggleModule,
    MatFormFieldModule,
    MatSelectModule,
    MatInputModule,
    MatCheckboxModule,
    MatSlideToggleModule,
    MatTooltipModule,
    ReactiveFormsModule,
    DatePipe,
    DecimalPipe,
    SlicePipe,
    TranslateModule,
    MatProgressBarModule,
    DataTableToolbarComponent,
    SkeletonLoaderComponent,
    EmptyStateComponent,
    AppBadgeComponent,
    DateRangeFilterComponent,
    IvapPaginatorComponent,
    IvapFormFieldDirective,
    PageHeaderComponent,
    ViewToggleComponent,
    EventListKpiComponent,
  ],
  templateUrl: './event-list.component.html',
  styleUrl: './event-list.component.scss',
})
export class EventListComponent extends EventListFacade {}
