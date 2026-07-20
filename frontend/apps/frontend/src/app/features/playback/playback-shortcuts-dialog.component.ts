import { Component, inject } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { MatIconModule } from '@angular/material/icon';
import { TranslateModule } from '@ngx-translate/core';

@Component({
  selector: 'app-playback-shortcuts-dialog',
  standalone: true,
  host: { class: 'ivap-m3-native block' },
  imports: [MatDialogModule, MatButtonModule, MatIconModule, TranslateModule],
  template: `
    <h2 mat-dialog-title class="flex items-center gap-2 m-0 text-base" style="color: var(--text-primary);">
      <mat-icon style="color: var(--accent-cyan);">keyboard</mat-icon>
      {{ 'PLAYBACK.SHORTCUTS_TITLE' | translate }}
    </h2>
    <mat-dialog-content class="!pt-2">
      <ul class="list-none m-0 p-0 space-y-2 text-sm" style="color: var(--text-secondary);">
        <li class="flex justify-between gap-4">
          <span>{{ 'PLAYBACK.SC_PLAY_PAUSE' | translate }}</span>
          <kbd class="font-mono text-xs px-2 py-0.5 rounded" style="background: var(--bg-input);">Space</kbd>
        </li>
        <li class="flex justify-between gap-4">
          <span>{{ 'PLAYBACK.SC_SEEK' | translate }}</span>
          <kbd class="font-mono text-xs px-2 py-0.5 rounded" style="background: var(--bg-input);">← →</kbd>
        </li>
        <li class="flex justify-between gap-4">
          <span>{{ 'PLAYBACK.SC_FULLSCREEN' | translate }}</span>
          <kbd class="font-mono text-xs px-2 py-0.5 rounded" style="background: var(--bg-input);">F</kbd>
        </li>
        <li class="flex justify-between gap-4">
          <span>{{ 'PLAYBACK.SC_MUTE' | translate }}</span>
          <kbd class="font-mono text-xs px-2 py-0.5 rounded" style="background: var(--bg-input);">M</kbd>
        </li>
        <li class="flex justify-between gap-4">
          <span>{{ 'PLAYBACK.SC_CLIP_NEXT_PREV' | translate }}</span>
          <kbd class="font-mono text-xs px-2 py-0.5 rounded" style="background: var(--bg-input);">N / P</kbd>
        </li>
        <li class="flex justify-between gap-4">
          <span>{{ 'PLAYBACK.SC_SPEED' | translate }}</span>
          <kbd class="font-mono text-xs px-2 py-0.5 rounded" style="background: var(--bg-input);">[ ]</kbd>
        </li>
        <li class="flex justify-between gap-4">
          <span>{{ 'PLAYBACK.SC_HELP' | translate }}</span>
          <kbd class="font-mono text-xs px-2 py-0.5 rounded" style="background: var(--bg-input);">?</kbd>
        </li>
      </ul>
    </mat-dialog-content>
    <mat-dialog-actions align="end">
      <button mat-stroked-button type="button" (click)="close()" class="!rounded-lg">
        {{ 'COMMON.CLOSE' | translate }}
      </button>
    </mat-dialog-actions>
  `,
})
export class PlaybackShortcutsDialogComponent {
  private ref = inject(MatDialogRef<PlaybackShortcutsDialogComponent>);

  close(): void {
    this.ref.close();
  }
}
