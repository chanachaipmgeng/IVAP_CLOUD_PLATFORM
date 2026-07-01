import { Component, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { MatIconModule } from '@angular/material/icon';
import { TranslateModule } from '@ngx-translate/core';
import { trigger, state, style, transition, animate } from '@angular/animations';
import { LANDING_FAQ_ITEMS } from './landing.models';

@Component({
  selector: 'app-landing-faq',
  standalone: true,
  imports: [CommonModule, MatIconModule, TranslateModule],
  templateUrl: './landing-faq.component.html',
  styleUrl: './landing-faq.component.scss',
  animations: [
    trigger('expandCollapse', [
      state('collapsed', style({ height: '0px', opacity: 0, overflow: 'hidden' })),
      state('expanded', style({ height: '*', opacity: 1, overflow: 'hidden' })),
      transition('collapsed <=> expanded', animate('300ms cubic-bezier(0.4, 0, 0.2, 1)'))
    ])
  ]
})
export class LandingFaqComponent {
  readonly items = LANDING_FAQ_ITEMS;
  openIndex = signal<number | null>(null);

  toggle(index: number): void {
    if (this.openIndex() === index) {
      this.openIndex.set(null);
    } else {
      this.openIndex.set(index);
    }
  }
}
