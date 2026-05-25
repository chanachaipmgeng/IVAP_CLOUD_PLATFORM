import { Component } from '@angular/core';
import { MatIconModule } from '@angular/material/icon';
import { TranslateModule } from '@ngx-translate/core';

@Component({
  selector: 'app-landing-about',
  standalone: true,
  imports: [MatIconModule, TranslateModule],
  templateUrl: './landing-about.component.html',
  styleUrl: './landing-about.component.scss',
})
export class LandingAboutComponent {}
