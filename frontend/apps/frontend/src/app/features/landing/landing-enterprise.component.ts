import { Component } from '@angular/core';
import { MatIconModule } from '@angular/material/icon';
import { TranslateModule } from '@ngx-translate/core';

@Component({
  selector: 'app-landing-enterprise',
  standalone: true,
  imports: [MatIconModule, TranslateModule],
  templateUrl: './landing-enterprise.component.html',
  styleUrl: './landing-enterprise.component.scss',
})
export class LandingEnterpriseComponent {}
