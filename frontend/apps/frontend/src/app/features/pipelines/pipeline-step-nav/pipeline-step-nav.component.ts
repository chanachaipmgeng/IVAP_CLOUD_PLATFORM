import { Component, input, output } from '@angular/core';
import { MatIconModule } from '@angular/material/icon';
import { TranslateModule } from '@ngx-translate/core';

export interface PipelineStepNavMeta {
  readonly icon: string;
  readonly color: string;
  readonly bg: string;
}

@Component({
  selector: 'app-pipeline-step-nav',
  standalone: true,
  imports: [MatIconModule, TranslateModule],
  templateUrl: './pipeline-step-nav.component.html',
  styleUrl: './pipeline-step-nav.component.scss',
})
export class PipelineStepNavComponent {
  readonly currentIndex = input.required<number>();
  readonly stepNavMeta = input.required<readonly PipelineStepNavMeta[]>();
  readonly canNavigate = input.required<(index: number) => boolean>();
  readonly isDone = input.required<(index: number) => boolean>();

  readonly navigate = output<number>();
}
