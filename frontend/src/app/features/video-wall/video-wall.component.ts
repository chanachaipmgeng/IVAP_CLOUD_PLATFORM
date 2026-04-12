import { Component, DestroyRef, inject, OnInit, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatSelectModule } from '@angular/material/select';
import { MatIconModule } from '@angular/material/icon';
import { Subscription } from 'rxjs';
import { PipelineResponse } from '../../core/models';
import { PipelineService } from '../../core/services/pipeline.service';
import { WebSocketService } from '../../core/services/websocket.service';

@Component({
  selector: 'app-video-wall',
  standalone: true,
  imports: [MatFormFieldModule, MatSelectModule, MatIconModule],
  template: `
    <div class="space-y-4">
      <div>
        <h1 class="text-2xl font-bold" style="color: var(--text-primary);">Video wall</h1>
        <p class="text-sm mt-1" style="color: var(--text-muted);">Up to 4 live pipeline streams (WebSocket)</p>
      </div>
      <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
        @for (i of [0, 1, 2, 3]; track i) {
          <div class="rounded-xl overflow-hidden cyber-border" style="background: var(--bg-card);">
            <div class="p-2 border-b border-gray-800">
              <mat-form-field appearance="outline" class="w-full dense-field !text-sm">
                <mat-label>Pipeline {{ i + 1 }}</mat-label>
                <mat-select [value]="slotIds()[i]" (valueChange)="setSlot(i, $event)">
                  <mat-option value="">— Off —</mat-option>
                  @for (p of pipelines(); track p.id) {
                    <mat-option [value]="p.id">{{ p.id.slice(0, 8) }} · {{ p.status }}</mat-option>
                  }
                </mat-select>
              </mat-form-field>
            </div>
            <div class="aspect-video bg-black flex items-center justify-center">
              @if (slotIds()[i]) {
                <img [id]="imgId(i)" class="w-full h-full object-contain" alt="live" />
              } @else {
                <mat-icon class="!text-4xl" style="color: var(--text-muted);">videocam_off</mat-icon>
              }
            </div>
          </div>
        }
      </div>
    </div>
  `,
})
export class VideoWallComponent implements OnInit {
  private pipelineService = inject(PipelineService);
  private wsService = inject(WebSocketService);
  private destroyRef = inject(DestroyRef);

  pipelines = signal<PipelineResponse[]>([]);
  slotIds = signal<string[]>(['', '', '', '']);
  private subs: (Subscription | undefined)[] = [undefined, undefined, undefined, undefined];

  imgId(i: number): string {
    return `video-wall-slot-${i}`;
  }

  ngOnInit(): void {
    this.pipelineService.list().subscribe({
      next: (rows) => {
        const list = Array.isArray(rows) ? rows : [];
        this.pipelines.set(list.filter((p) => p.status === 'running'));
      },
    });
  }

  setSlot(slot: number, value: string): void {
    const next = [...this.slotIds()];
    next[slot] = value ?? '';
    this.slotIds.set(next);
    this.onSlotChange(slot);
  }

  onSlotChange(slot: number): void {
    this.subs[slot]?.unsubscribe();
    this.subs[slot] = undefined;
    const id = this.slotIds()[slot]?.trim();
    if (!id) return;
    const iid = this.imgId(slot);
    this.subs[slot] = this.wsService
      .connectStream(id)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (blob: Blob) => {
          const el = document.getElementById(iid) as HTMLImageElement | null;
          if (!el) return;
          const url = URL.createObjectURL(blob);
          el.src = url;
          setTimeout(() => URL.revokeObjectURL(url), 150);
        },
      });
  }
}
