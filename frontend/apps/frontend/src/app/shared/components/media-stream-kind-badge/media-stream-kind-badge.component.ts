import { ChangeDetectionStrategy, Component, input } from '@angular/core';
import { TranslateModule } from '@ngx-translate/core';
import { MediaStreamKind, mediaStreamKindI18nKey } from '../../../core/models/media-stream-kind';

@Component({
  selector: 'app-media-stream-kind-badge',
  standalone: true,
  imports: [TranslateModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (kinds().length) {
      <div class="flex flex-wrap gap-1.5" [class]="hostClass()">
        @for (k of kinds(); track k) {
          <span
            class="px-2 py-0.5 rounded-md text-[10px] font-semibold uppercase tracking-wide border"
            style="background: rgba(6, 182, 212, 0.12); color: var(--accent-cyan); border-color: rgba(6, 182, 212, 0.35);"
          >
            {{ streamKindKey(k) | translate }}
          </span>
        }
      </div>
    }
  `,
})
export class MediaStreamKindBadgeComponent {
  kinds = input<MediaStreamKind[]>([]);
  hostClass = input('');

  streamKindKey(kind: MediaStreamKind): string {
    return mediaStreamKindI18nKey(kind);
  }
}
