import { Component } from '@angular/core';
import { RouterOutlet } from '@angular/router';
import { TranslateModule } from '@ngx-translate/core';
import { CamerasNavComponent } from './cameras-nav.component';

@Component({
  selector: 'app-cameras-layout',
  standalone: true,
  imports: [RouterOutlet, TranslateModule, CamerasNavComponent],
  templateUrl: './cameras-layout.component.html',
  styleUrl: './cameras-layout.component.scss',
})
export class CamerasLayoutComponent {}
