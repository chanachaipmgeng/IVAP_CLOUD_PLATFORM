import { Component } from '@angular/core';
import { RouterOutlet } from '@angular/router';
import { CamerasNavComponent } from './cameras-nav.component';
import { PageHeaderComponent } from '@app/shared/components/page-header/page-header.component';

@Component({
  selector: 'app-cameras-layout',
  standalone: true,
  imports: [RouterOutlet, CamerasNavComponent, PageHeaderComponent],
  templateUrl: './cameras-layout.component.html',
  styleUrl: './cameras-layout.component.scss',
})
export class CamerasLayoutComponent {}
