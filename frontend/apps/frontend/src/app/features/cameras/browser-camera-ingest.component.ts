import { Component, DestroyRef, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { combineLatest, distinctUntilChanged, map } from 'rxjs';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { TranslateModule } from '@ngx-translate/core';
import { InlineBrowserWebcamPushComponent } from '@app/shared/components/inline-browser-webcam-push/inline-browser-webcam-push.component';

/** เส้นทางเต็ม — ยังใช้ได้; ตัวส่งภาพใช้ ``InlineBrowserWebcamPushComponent`` เหมือนหน้าอื่น */
@Component({
  selector: 'app-browser-camera-ingest',
  standalone: true,
  host: { class: 'ivap-m3-native block' },
  imports: [
    MatButtonModule,
    MatIconModule,
    TranslateModule,
    RouterLink,
    InlineBrowserWebcamPushComponent,
  ],
  template: `
    <div class="mx-auto max-w-lg p-4 space-y-4" style="color: var(--text-primary);">
      <a routerLink="/app/cameras" class="text-sm inline-flex items-center gap-1" style="color: var(--accent-cyan);">
        <mat-icon class="!w-4 !h-4 !text-base">arrow_back</mat-icon>
        {{ 'BROWSER_INGEST.BACK' | translate }}
      </a>
      <header class="page-header">
        <div class="page-header-title">
          <h1 class="page-title page-title--compact m-0">{{ 'BROWSER_INGEST.TITLE' | translate }}</h1>
          <p class="page-subtitle">{{ 'BROWSER_INGEST.HINT' | translate }}</p>
        </div>
      </header>
      @if (feedId()) {
        <app-inline-browser-webcam-push
          [feedId]="feedId()"
          [autoStart]="wantAutostart()"
          [compact]="false"
        />
      }
    </div>
  `,
})
export class BrowserCameraIngestComponent {
  private route = inject(ActivatedRoute);
  private destroyRef = inject(DestroyRef);

  feedId = signal('');
  wantAutostart = signal(false);

  constructor() {
    combineLatest([this.route.paramMap, this.route.queryParamMap])
      .pipe(
        map(([pm, qm]) => ({
          id: pm.get('feedId') ?? '',
          autostart: qm.get('autostart') === '1' || qm.get('autostart') === 'true',
        })),
        distinctUntilChanged((a, b) => a.id === b.id && a.autostart === b.autostart),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe(({ id, autostart }) => {
        this.feedId.set(id);
        this.wantAutostart.set(autostart);
      });
  }
}
