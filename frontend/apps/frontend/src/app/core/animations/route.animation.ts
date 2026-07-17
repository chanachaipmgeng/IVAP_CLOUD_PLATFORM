import {
  trigger,
  transition,
  style,
  animate,
  query,
  group,
} from '@angular/animations';

/** Route enter/leave — opacity only (no translateY) so page content stays top-aligned. */
export const routeFadeAnimation = trigger('routeAnimation', [
  transition('* <=> *', [
    query(':enter', [style({ opacity: 0 })], { optional: true }),

    group([
      query(':leave', [animate('160ms ease-in', style({ opacity: 0 }))], { optional: true }),
      query(':enter', [animate('220ms 80ms ease-out', style({ opacity: 1 }))], { optional: true }),
    ]),
  ]),
]);
