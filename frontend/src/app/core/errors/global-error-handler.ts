import { ErrorHandler, Injectable, Injector } from '@angular/core';
import { ToastrService } from 'ngx-toastr';
import { TranslateService } from '@ngx-translate/core';

@Injectable()
export class GlobalErrorHandler implements ErrorHandler {
  constructor(private injector: Injector) {}

  /** Throttle — suppress repeat toasts within 3 seconds */
  private lastToastAt = 0;
  private static readonly THROTTLE_MS = 3000;

  handleError(error: any): void {
    console.error('GlobalErrorHandler caught an error:', error);

    const msg = error?.message ?? '';
    if (
      msg.includes('ExpressionChangedAfterItHasBeenCheckedError') ||
      msg.includes('Loading chunk') ||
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
}
