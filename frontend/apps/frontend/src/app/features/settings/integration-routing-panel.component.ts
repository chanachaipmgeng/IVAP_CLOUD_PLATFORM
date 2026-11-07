import { Component } from '@angular/core';
import { ReactiveFormsModule } from '@angular/forms';
import { DatePipe } from '@angular/common';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { MatSlideToggleModule } from '@angular/material/slide-toggle';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatTableModule } from '@angular/material/table';
import { MatTooltipModule } from '@angular/material/tooltip';
import { TranslateModule } from '@ngx-translate/core';
import { IvapFormFieldDirective } from '@app/shared/components/ivap-form-field/ivap-form-field.directive';
import { IntegrationRoutingLogsComponent } from './integration-routing-logs.component';
import { IntegrationRoutingPanelFacade } from './integration-routing-panel.facade';

/**
 * Integration routing panel container — template wiring only.
 * State + actions live in {@link IntegrationRoutingPanelFacade}; logs strip is presentational.
 */
@Component({
  selector: 'app-integration-routing-panel',
  standalone: true,
  host: { class: 'ivap-m3-native block' },
  imports: [
    ReactiveFormsModule,
    DatePipe,
    MatFormFieldModule,
    MatInputModule,
    MatSelectModule,
    MatSlideToggleModule,
    MatButtonModule,
    MatIconModule,
    MatTableModule,
    MatTooltipModule,
    TranslateModule,
    IvapFormFieldDirective,
    IntegrationRoutingLogsComponent,
  ],
  templateUrl: './integration-routing-panel.component.html',
})
export class IntegrationRoutingPanelComponent extends IntegrationRoutingPanelFacade {}
