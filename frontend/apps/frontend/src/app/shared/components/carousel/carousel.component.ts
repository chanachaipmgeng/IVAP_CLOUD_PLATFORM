import {
  Component,
  ElementRef,
  Input,
  ViewChild,
  ChangeDetectionStrategy,
  AfterViewInit,
  OnDestroy,
  HostListener,
  signal,
} from '@angular/core';
import { CommonModule } from '@angular/common';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';

export type CarouselLayout = 'uncontained' | 'multi-browse' | 'hero';

@Component({
  selector: 'app-carousel',
  standalone: true,
  imports: [CommonModule, MatButtonModule, MatIconModule],
  templateUrl: './carousel.component.html',
  styleUrls: ['./carousel.component.scss'],
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: {
    '[class.app-carousel--uncontained]': 'layout === "uncontained"',
    '[class.app-carousel--multi-browse]': 'layout === "multi-browse"',
    '[class.app-carousel--hero]': 'layout === "hero"',
  }
})
export class CarouselComponent implements AfterViewInit, OnDestroy {
  @Input() layout: CarouselLayout = 'uncontained';
  @Input() itemWidth: string = '320px'; // Useful for multi-browse
  @Input() gap: string = '16px';
  @Input() showArrows: boolean = true;

  @ViewChild('scrollContainer') scrollContainer!: ElementRef<HTMLElement>;

  canScrollLeft = signal(false);
  canScrollRight = signal(true);

  private resizeObserver?: ResizeObserver;

  ngAfterViewInit() {
    this.checkScroll();
    
    // Listen to resize events to update arrow visibility
    if (typeof ResizeObserver !== 'undefined' && this.scrollContainer) {
      this.resizeObserver = new ResizeObserver(() => this.checkScroll());
      this.resizeObserver.observe(this.scrollContainer.nativeElement);
    }
  }

  ngOnDestroy() {
    if (this.resizeObserver) {
      this.resizeObserver.disconnect();
    }
  }

  @HostListener('window:resize')
  onWindowResize() {
    this.checkScroll();
  }

  onScroll() {
    this.checkScroll();
  }

  scrollLeft() {
    if (!this.scrollContainer) return;
    const el = this.scrollContainer.nativeElement;
    // Scroll by roughly the width of the container
    el.scrollBy({ left: -el.clientWidth * 0.8, behavior: 'smooth' });
  }

  scrollRight() {
    if (!this.scrollContainer) return;
    const el = this.scrollContainer.nativeElement;
    el.scrollBy({ left: el.clientWidth * 0.8, behavior: 'smooth' });
  }

  private checkScroll() {
    if (!this.scrollContainer) return;
    const el = this.scrollContainer.nativeElement;
    // Allow 2px tolerance for rounding issues
    this.canScrollLeft.set(el.scrollLeft > 2);
    this.canScrollRight.set(Math.ceil(el.scrollLeft + el.clientWidth) < el.scrollWidth - 2);
  }
}
