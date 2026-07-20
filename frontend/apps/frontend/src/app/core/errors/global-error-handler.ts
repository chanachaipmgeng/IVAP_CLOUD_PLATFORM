import { ErrorHandler, Injectable, Injector, inject } from '@angular/core';
import { ToastrService } from 'ngx-toastr';
import { TranslateService } from '@ngx-translate/core';

@Injectable()
export class GlobalErrorHandler implements ErrorHandler {
  private injector = inject(Injector);

  /** Throttle — suppress repeat toasts within 3 seconds */
  private lastToastAt = 0;
  private static readonly THROTTLE_MS = 3000;
  private static readonly CHUNK_RELOAD_KEY = 'ivap_chunk_reload_attempted';

  handleError(error: unknown): void {
    console.error('GlobalErrorHandler caught an error:', error);

    const msg = this.errorMessage(error);
    if (this.isChunkLoadFailure(msg)) {
      this.handleChunkLoadFailure();
      return;
    }

    if (
      msg.includes('ExpressionChangedAfterItHasBeenCheckedError') ||
      msg.includes('NG0')
    ) {
      return;
    }

    const now = Date.now();
    if (now - this.lastToastAt < GlobalErrorHandler.THROTTLE_MS) {
      return;
    }
    this.lastToastAt = now;

    try {
      const toastr = this.injector.get(ToastrService);
      const translate = this.injector.get(TranslateService);
      toastr.error(
        translate.instant('ERROR.GENERIC_MESSAGE'),
        translate.instant('ERROR.GENERIC_TITLE'),
        {
          timeOut: 5000,
          progressBar: true,
          closeButton: true,
        },
      );
    } catch {
      // ToastrService or TranslateService may not be ready during bootstrap
    }
  }

  private errorMessage(error: unknown): string {
    if (error instanceof Error) {
      return error.message;
    }
    if (typeof error === 'string') {
      return error;
    }
    return String((error as { message?: string })?.message ?? error ?? '');
  }

  private isChunkLoadFailure(msg: string): boolean {
    return (
      msg.includes('Loading chunk') ||
      msg.includes('Failed to fetch dynamically imported module') ||
      msg.includes('Importing a module script failed') ||
      msg.includes('error loading dynamically imported module')
    );
  }

  /** Stale hashed chunks after deploy/HMR — reload once, then show a targeted toast. */
  private handleChunkLoadFailure(): void {
    console.warn('Lazy chunk failed to load (stale cache or interrupted deploy).');
    try {
      if (!sessionStorage.getItem(GlobalErrorHandler.CHUNK_RELOAD_KEY)) {
        sessionStorage.setItem(GlobalErrorHandler.CHUNK_RELOAD_KEY, '1');
        globalThis.location.reload();
        return;
      }
      sessionStorage.removeItem(GlobalErrorHandler.CHUNK_RELOAD_KEY);
    } catch {
      /* sessionStorage unavailable */
    }

    try {
      const toastr = this.injector.get(ToastrService);
      const translate = this.injector.get(TranslateService);
      toastr.warning(
        translate.instant('ERROR.CHUNK_LOAD_MESSAGE'),
        translate.instant('ERROR.CHUNK_LOAD_TITLE'),
        { timeOut: 8000, progressBar: true, closeButton: true },
      );
    } catch {
      /* bootstrap */
    }
  }
}
