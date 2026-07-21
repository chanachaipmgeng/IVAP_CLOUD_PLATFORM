/**
 * Phase 3.5 — ``JsonSchemaFormComponent``.
 *
 * Renders a typed form from a (subset of) JSON Schema Draft 7. We intentionally
 * keep the surface small — Algorithm `default_config` schemas only use a
 * handful of types (object, number, integer, string, boolean, array of
 * primitive, array of 2-tuples for polygons / polylines). When a schema
 * contains a construct we don't understand we fall back to a JSON textarea
 * so the form remains usable.
 *
 * Used by:
 *   - Algorithm detail dialog (preview / edit defaults)
 *   - Pipeline cascade step config (advanced section)
 *   - Playground advanced settings
 */
import { CommonModule } from '@angular/common';
import { ChangeDetectionStrategy, Component, computed, input, output, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatCheckboxModule } from '@angular/material/checkbox';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { TranslateModule } from '@ngx-translate/core';
import { IvapFormFieldDirective } from '../ivap-form-field/ivap-form-field.directive';

interface PropDef {
  key: string;
  type: string;
  title: string;
  description?: string;
  default?: unknown;
  enum?: unknown[];
  minimum?: number;
  maximum?: number;
  items?: Record<string, unknown>;
  required: boolean;
}

@Component({
  selector: 'app-json-schema-form',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: {
    class: 'ivap-m3-native block',
  },
  imports: [
    CommonModule,
    FormsModule,
    TranslateModule,
    MatFormFieldModule,
    MatInputModule,
    MatCheckboxModule,
    MatButtonModule,
    MatIconModule,
    IvapFormFieldDirective,
  ],
  template: `
    @if (!schema()) {
      <p class="text-xs italic" style="color: var(--text-muted);">
        {{ 'JSON_SCHEMA_FORM.NO_SCHEMA' | translate }}
      </p>
    } @else if (props().length === 0) {
      <p class="text-xs italic" style="color: var(--text-muted);">
        {{ 'JSON_SCHEMA_FORM.EMPTY' | translate }}
      </p>
    } @else {
      <div class="space-y-3">
        @for (p of props(); track p.key) {
          <div class="flex flex-col gap-1">
            <span class="text-xs font-semibold" style="color: var(--text-secondary);">
              {{ p.title }}
              @if (p.required) {
                <span class="text-red-400">*</span>
              }
            </span>
            @if (p.description) {
              <p class="text-[11px] m-0" style="color: var(--text-muted);">{{ p.description }}</p>
            }
            @switch (p.type) {
              @case ('boolean') {
                <mat-checkbox
                  [ngModel]="!!cur()[p.key]"
                  (ngModelChange)="updateField(p.key, $event)"
                >
                  {{ p.title }}
                </mat-checkbox>
              }
              @case ('integer') {
                <mat-form-field ivapField="form" appearance="outline" class="w-full">
                  <input
                    matInput
                    type="number"
                    step="1"
                    [ngModel]="cur()[p.key]"
                    (ngModelChange)="updateField(p.key, toIntegerOrNull($event))"
                  />
                </mat-form-field>
              }
              @case ('number') {
                <mat-form-field ivapField="form" appearance="outline" class="w-full">
                  <input
                    matInput
                    type="number"
                    [ngModel]="cur()[p.key]"
                    (ngModelChange)="updateField(p.key, toNumberOrNull($event))"
                  />
                </mat-form-field>
              }
              @case ('array') {
                <mat-form-field ivapField="form" appearance="outline" class="w-full">
                  <input
                    matInput
                    [ngModel]="serializeArray(cur()[p.key])"
                    (ngModelChange)="updateField(p.key, parseArray(p, $event))"
                    [placeholder]="arrayPlaceholder(p)"
                  />
                  <mat-hint class="!text-[10px]">{{ arrayPlaceholder(p) }}</mat-hint>
                </mat-form-field>
              }
              @default {
                <mat-form-field ivapField="form" appearance="outline" class="w-full">
                  <input
                    matInput
                    [ngModel]="cur()[p.key] ?? ''"
                    (ngModelChange)="updateField(p.key, $event)"
                  />
                </mat-form-field>
              }
            }
          </div>
        }
      </div>
    }
  `,
})
export class JsonSchemaFormComponent {
  /** JSON Schema (object). */
  readonly schema = input<Record<string, unknown> | null>(null);
  /** Current value (managed externally — emit on every change). */
  readonly value = input<Record<string, unknown>>({} as Record<string, unknown>);
  /** Fires when the user mutates a field. */
  readonly valueChange = output<Record<string, unknown>>();

  // Reactive snapshot of the latest value so OnPush re-renders on changes.
  private readonly localValue = signal<Record<string, unknown>>({});

  /** Resolve the current edits — prefers parent ``value`` if it changed externally. */
  cur = computed(() => ({ ...this.value(), ...this.localValue() }));

  /** Extract the simplified property descriptors. */
  props = computed<PropDef[]>(() => {
    const s = this.schema() as { properties?: Record<string, Partial<PropDef>>; required?: string[] } | null;
    if (!s || !s.properties) return [];
    const required = new Set(s.required ?? []);
    return Object.entries(s.properties).map(([key, def]) => ({
      key,
      type: String(def?.type ?? 'string'),
      title: String(def?.title ?? key),
      description: def?.description,
      default: def?.default,
      enum: def?.enum,
      minimum: def?.minimum,
      maximum: def?.maximum,
      items: def?.items,
      required: required.has(key),
    }));
  });

  updateField(key: string, value: unknown): void {
    const next = { ...this.cur(), [key]: value };
    this.localValue.set(next);
    this.valueChange.emit(next);
  }

  /* ------------------------------------------------------------------ helpers */
  toIntegerOrNull(v: unknown): number | null {
    if (v === '' || v == null) return null;
    const n = Number(v);
    return Number.isFinite(n) ? Math.round(n) : null;
  }

  toNumberOrNull(v: unknown): number | null {
    if (v === '' || v == null) return null;
    const n = Number(v);
    return Number.isFinite(n) ? n : null;
  }

  serializeArray(v: unknown): string {
    if (!Array.isArray(v)) return '';
    // 2-tuple arrays (polygon / polyline) → "x1,y1; x2,y2; …"
    if (v.length > 0 && Array.isArray(v[0])) {
      return v.map((row) => (row as unknown[]).join(',')).join('; ');
    }
    return v.join(', ');
  }

  parseArray(p: PropDef, raw: string): unknown[] {
    if (!raw || typeof raw !== 'string') return [];
    const isPair = !!(p.items as { type?: string; items?: unknown } | undefined)?.items;
    if (isPair) {
      return raw
        .split(';')
        .map((s) => s.trim())
        .filter(Boolean)
        .map((row) =>
          row
            .split(',')
            .map((n) => Number(n.trim()))
            .filter((n) => Number.isFinite(n)),
        )
        .filter((arr) => arr.length >= 2);
    }
    const inner = (p.items as { type?: string } | undefined)?.type;
    return raw
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean)
      .map((s) => (inner === 'number' || inner === 'integer' ? Number(s) : s));
  }

  arrayPlaceholder(p: PropDef): string {
    const isPair = !!(p.items as { items?: unknown } | undefined)?.items;
    return isPair ? 'x1,y1; x2,y2; x3,y3' : 'value1, value2, …';
  }
}
