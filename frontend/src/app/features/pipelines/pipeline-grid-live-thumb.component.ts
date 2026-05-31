import { ChangeDetectionStrategy, Component, input } from '@angular/core';
import { MediaStreamKind } from '../../core/models/media-stream-kind';
import { MediaPlayerComponent } from '../../shared/components/media-player/media-player.component';

/** Lightweight WS JPEG thumb for pipeline grid cards (max concurrent slots enforced by parent). */
@Component({
  selector: 'app-pipeline-grid-live-thumb',
  standalone: true,
  imports: [MediaPlayerComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <app-media-player
      variant="ws_canvas"
      [kinds]="kinds"
      [showKindBadge]="false"
      [showFullscreenButton]="false"
      [shellClass]="'absolute inset-0 w-full h-full min-h-0'"
      [hostBg]="'var(--media-viewport-bg)'"
      wsType="pipeline"
      [wsConnectionId]="pipelineId()"
      [wsOverlayEnabled]="false"
      [wsStreamTimeoutMs]="15000"
      wsSurfaceClass="relative w-full h-full min-h-0"
      wsCanvasClass="w-full h-full object-cover select-none"
    />
  `,
})
export class PipelineGridLiveThumbComponent {
  pipelineId = input.required<string>();
  readonly kinds = [MediaStreamKind.PipelineWebSocket];
}
