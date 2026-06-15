import { Component, input } from '@angular/core';

@Component({
  selector: 'app-skeleton-loader',
  standalone: true,
  template: `
    <div class="animate-pulse space-y-4 w-full" [class]="containerClass()">
      @for (i of getArray(count()); track i) {
        <div
          class="rounded-lg"
          [class]="itemClass()"
          [style.height]="type() === 'card' ? '120px' : height()"
          [style.width]="width()"
          style="background: rgba(100, 116, 139, 0.2);"
        ></div>
      }
    </div>
  `,
})
export class SkeletonLoaderComponent {
  readonly count = input<number | string>(1);
  readonly type = input('line');
  readonly height = input('20px');
  readonly width = input('100%');
  readonly containerClass = input('');
  readonly itemClass = input('');

  getArray(n: number | string): number[] {
    const num = Number(n);
    if (isNaN(num) || num <= 0) return [0];
    return Array(num)
      .fill(0)
      .map((x, i) => i);
  }
}
