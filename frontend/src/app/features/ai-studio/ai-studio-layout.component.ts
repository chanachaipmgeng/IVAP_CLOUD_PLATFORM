import { Component } from '@angular/core';
import { RouterOutlet } from '@angular/router';
import { TranslateModule } from '@ngx-translate/core';
import { AiStudioNavComponent } from './ai-studio-nav.component';

@Component({
  selector: 'app-ai-studio-layout',
  standalone: true,
  imports: [RouterOutlet, TranslateModule, AiStudioNavComponent],
  templateUrl: './ai-studio-layout.component.html',
})
export class AiStudioLayoutComponent {}
