import { Component, Input } from '@angular/core';

@Component({
  selector: 'app-skeleton-loader',
  standalone: true,
  template: `
    <div class="animate-pulse space-y-4 w-full" [class]="containerClass">
      @for (i of getArray(count); track i) {
        <div class="bg-gray-700/50 rounded-lg" [class]="itemClass" [style.height]="height" [style.width]="width"></div>
      }
    </div>
  `
})
export class SkeletonLoaderComponent {
  @Input() count = 1;
  @Input() height = '20px';
  @Input() width = '100%';
  @Input() containerClass = '';
  @Input() itemClass = '';

  getArray(n: number): number[] {
    return Array(n).fill(0).map((x, i) => i);
  }
}
