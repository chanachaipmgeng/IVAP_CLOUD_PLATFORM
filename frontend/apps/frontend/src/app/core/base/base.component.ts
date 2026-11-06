import { Component, OnDestroy } from '@angular/core';
import { Observable, Subject, Subscription } from 'rxjs';
import { takeUntil } from 'rxjs/operators';

/**
 * Abstract base component that provides automatic subscription cleanup.
 *
 * Extend this when you have RxJS subscriptions that need to be
 * unsubscribed when the component is destroyed.
 *
 * For signal-only components (preferred in AI_VISION) this is not needed.
 */
@Component({ template: '' })
export abstract class BaseComponent implements OnDestroy {
  protected readonly destroy$ = new Subject<void>();
  private subs: Subscription[] = [];

  ngOnDestroy(): void {
    this.destroy$.next();
    this.destroy$.complete();
    this.subs.forEach((s) => s.unsubscribe());
    this.subs = [];
  }

  /** Subscribe with auto-unsubscribe on destroy. */
  protected subscribe<T>(
    obs: Observable<T>,
    next?: (v: T) => void,
    error?: (e: unknown) => void,
  ): Subscription {
    const sub = obs.pipe(takeUntil(this.destroy$)).subscribe({
      next,
      error: error ?? ((e) => console.error('Subscription error:', e)),
    });
    this.subs.push(sub);
    return sub;
  }

  protected isActive(): boolean {
    return !this.destroy$.closed;
  }
}
