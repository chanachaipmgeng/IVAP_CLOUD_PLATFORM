/**
 * Phase 2.3 — Pipeline decision flow visualization.
 *
 * Renders an at-a-glance diagram of:
 *   Frame → Inference (confidence_threshold) → Cascade models (per-model
 *   confidence overrides) → Event trigger (event_threshold) → Label filter
 *   (event_label_mode/labels) → Notification
 *
 * Used in the right rail of ``pipeline-dialog`` so users immediately see what
 * each knob does. Pure presentational: takes ``flow`` as input and shows the
 * effective thresholds — no business logic here.
 */
import { CommonModule, DecimalPipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';
import { MatIconModule } from '@angular/material/icon';
import { MatTooltipModule } from '@angular/material/tooltip';
import { TranslateModule } from '@ngx-translate/core';

export interface DecisionFlowInput {
  inferenceConfidence: number;
  eventThreshold: number;
  faceThreshold?: number;
  cascade: Array<{
    code: string;
    confidence?: number | null;
    eventThreshold?: number | null;
    type?: string;
  }>;
  eventLabelMode?: 'any' | 'include' | 'exclude';
  eventLabels?: string[];
  notifyEnabled?: boolean;
}

@Component({
  selector: 'app-decision-flow',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [CommonModule, DecimalPipe, TranslateModule, MatIconModule, MatTooltipModule],
  template: `
    <div class="rounded-xl cyber-border p-3 space-y-2 text-xs" style="background: var(--bg-card);">
      <div class="flex items-center gap-2 mb-1">
        <mat-icon class="!text-base" style="color: var(--accent-cyan);">account_tree</mat-icon>
        <span class="text-[11px] font-semibold uppercase tracking-wider" style="color: var(--text-secondary);">
          {{ 'PIPELINES.DIALOG.DECISION_FLOW_TITLE' | translate }}
        </span>
      </div>

      <!-- Step 0 — Frame in -->
      <div class="flex items-center gap-2" style="color: var(--text-muted);">
        <span class="inline-flex w-5 h-5 rounded-full items-center justify-center text-[10px] font-bold"
          style="background: rgba(255,255,255,0.05); color: var(--text-secondary);">●</span>
        <span>{{ 'PIPELINES.DIALOG.DF_FRAME_IN' | translate }}</span>
      </div>
      <div class="h-3 ml-2.5 border-l" style="border-color: var(--border-color);"></div>

      <!-- Step 1 — Inference -->
      <div class="rounded-md p-2 border" style="background: rgba(6,182,212,0.06); border-color: rgba(6,182,212,0.25);">
        <div class="flex items-center justify-between gap-2">
          <div class="flex items-center gap-2">
            <mat-icon class="!text-base" style="color: var(--accent-cyan);">tune</mat-icon>
            <span class="font-semibold" style="color: var(--text-primary);">
              {{ 'PIPELINES.DIALOG.DF_INFERENCE' | translate }}
            </span>
          </div>
          <span class="font-mono tabular-nums" style="color: var(--accent-cyan);">
            ≥ {{ (flow().inferenceConfidence * 100) | number: '1.0-0' }}%
          </span>
        </div>
        <div class="ml-6 mt-1 text-[11px]" style="color: var(--text-muted);">
          {{ 'PIPELINES.DIALOG.DF_INFERENCE_HINT' | translate }}
        </div>
      </div>
      <div class="h-3 ml-2.5 border-l" style="border-color: var(--border-color);"></div>

      <!-- Step 2 — Cascade (optional) -->
      @if (flow().cascade.length > 0) {
        <div class="rounded-md p-2 border" style="background: rgba(139,92,246,0.06); border-color: rgba(139,92,246,0.25);">
          <div class="flex items-center gap-2 mb-1">
            <mat-icon class="!text-base" style="color: var(--accent-purple);">layers</mat-icon>
            <span class="font-semibold" style="color: var(--text-primary);">
              {{ 'PIPELINES.DIALOG.DF_CASCADE' | translate }} ({{ flow().cascade.length }})
            </span>
          </div>
          @for (m of flow().cascade; track m.code; let last = $last) {
            <div class="ml-6 flex items-center justify-between gap-2 text-[11px]">
              <span style="color: var(--text-secondary);">
                {{ $index + 1 }}. {{ m.code }} <span class="opacity-60">({{ m.type || 'model' }})</span>
              </span>
              <span class="font-mono tabular-nums" style="color: var(--accent-purple);">
                @if (m.confidence != null) {
                  ≥ {{ (m.confidence * 100) | number: '1.0-0' }}%
                } @else {
                  inherit
                }
              </span>
            </div>
            @if (!last) {
              <div class="h-2 ml-7 border-l" style="border-color: var(--border-color);"></div>
            }
          }
        </div>
        <div class="h-3 ml-2.5 border-l" style="border-color: var(--border-color);"></div>
      }

      <!-- Step 3 — Event trigger -->
      <div class="rounded-md p-2 border" style="background: rgba(34,197,94,0.06); border-color: rgba(34,197,94,0.25);">
        <div class="flex items-center justify-between gap-2">
          <div class="flex items-center gap-2">
            <mat-icon class="!text-base" style="color: var(--accent-green);">notification_important</mat-icon>
            <span class="font-semibold" style="color: var(--text-primary);">
              {{ 'PIPELINES.DIALOG.DF_EVENT' | translate }}
            </span>
          </div>
          <span class="font-mono tabular-nums" style="color: var(--accent-green);">
            ≥ {{ (flow().eventThreshold * 100) | number: '1.0-0' }}%
          </span>
        </div>
        <div class="ml-6 mt-1 text-[11px]" style="color: var(--text-muted);">
          {{ 'PIPELINES.DIALOG.DF_EVENT_HINT' | translate }}
        </div>
        @if (flow().faceThreshold != null) {
          <div class="ml-6 mt-0.5 text-[11px]" style="color: var(--text-muted);">
            <mat-icon class="!text-[12px] align-middle">face</mat-icon>
            face match ≥ {{ ((flow().faceThreshold ?? 0) * 100) | number: '1.0-0' }}%
          </div>
        }
      </div>
      <div class="h-3 ml-2.5 border-l" style="border-color: var(--border-color);"></div>

      <!-- Step 4 — Label filter -->
      <div class="rounded-md p-2 border" style="background: rgba(245,158,11,0.06); border-color: rgba(245,158,11,0.25);">
        <div class="flex items-center justify-between gap-2">
          <div class="flex items-center gap-2">
            <mat-icon class="!text-base" style="color: var(--accent-orange);">filter_list</mat-icon>
            <span class="font-semibold" style="color: var(--text-primary);">
              {{ 'PIPELINES.DIALOG.DF_LABELS' | translate }}
            </span>
          </div>
          <span class="font-mono uppercase text-[10px]" style="color: var(--accent-orange);">
            {{ effectiveLabelMode() }}
          </span>
        </div>
        @if (effectiveLabelMode() !== 'ANY' && (flow().eventLabels?.length ?? 0) > 0) {
          <div class="ml-6 mt-1 text-[11px] break-words" style="color: var(--text-muted);">
            {{ (flow().eventLabels ?? []).join(', ') }}
          </div>
        }
      </div>
      <div class="h-3 ml-2.5 border-l" style="border-color: var(--border-color);"></div>

      <!-- Step 5 — Notify -->
      <div class="flex items-center gap-2"
        [style.color]="flow().notifyEnabled ? 'var(--accent-cyan)' : 'var(--text-muted)'">
        <mat-icon class="!text-base">{{ flow().notifyEnabled ? 'campaign' : 'notifications_off' }}</mat-icon>
        <span class="font-semibold">
          {{ (flow().notifyEnabled ? 'PIPELINES.DIALOG.DF_NOTIFY_ON' : 'PIPELINES.DIALOG.DF_NOTIFY_OFF') | translate }}
        </span>
      </div>
    </div>
  `,
})
export class DecisionFlowComponent {
  readonly flow = input.required<DecisionFlowInput>();

  protected readonly effectiveLabelMode = computed(() => {
    const m = this.flow().eventLabelMode ?? 'any';
    return m.toUpperCase();
  });
}
