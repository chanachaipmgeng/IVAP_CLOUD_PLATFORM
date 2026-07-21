import { Injectable, inject, signal } from '@angular/core';
import { ToastrService } from 'ngx-toastr';
import { TranslateService } from '@ngx-translate/core';

export interface ErrorMessage {
  id: string;
  message: string;
  type: 'error' | 'warning' | 'info' | 'success';
  timestamp: Date;
}

/** Shape of HTTP/API failures this handler understands (HttpErrorResponse-compatible). */
export interface ApiErrorLike {
  status?: number;
  message?: string;
  error?: { detail?: string; message?: string };
}

@Injectable({ providedIn: 'root' })
export class ErrorHandlerService {
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);

  private _errors = signal<ErrorMessage[]>([]);
  readonly errors = this._errors.asReadonly();

  showError(message: string, duration = 5000): string {
    this.toastr.error(message, this.translate.instant('ERROR_HANDLER.TITLE_ERROR'), { timeOut: duration });
    return this.push(message, 'error', duration);
  }

  showWarning(message: string, duration = 4000): string {
    this.toastr.warning(message, this.translate.instant('ERROR_HANDLER.TITLE_WARNING'), { timeOut: duration });
    return this.push(message, 'warning', duration);
  }

  showInfo(message: string, duration = 3000): string {
    this.toastr.info(message, this.translate.instant('ERROR_HANDLER.TITLE_INFO'), { timeOut: duration });
    return this.push(message, 'info', duration);
  }

  showSuccess(message: string, duration = 3000): string {
    this.toastr.success(message, this.translate.instant('ERROR_HANDLER.TITLE_SUCCESS'), { timeOut: duration });
    return this.push(message, 'success', duration);
  }

  handleApiError(error: ApiErrorLike | null | undefined): string {
    const message = this.resolveMessage(error);
    return this.showError(message);
  }

  handleApiSuccess(message?: string): string {
    return this.showSuccess(message || this.translate.instant('ERROR_HANDLER.ACTION_SUCCESS'));
  }

  removeError(id: string): void {
    this._errors.update((list) => list.filter((e) => e.id !== id));
  }

  clearAll(): void {
    this._errors.set([]);
  }

  private resolveMessage(error: ApiErrorLike | null | undefined): string {
    if (error?.status === 0)
      return this.translate.instant('ERROR_HANDLER.NETWORK_ERROR');
    if (error?.status === 401) return this.translate.instant('ERROR_HANDLER.UNAUTHORIZED');
    if (error?.status === 403) return this.translate.instant('ERROR_HANDLER.FORBIDDEN');
    if (error?.status === 404) return this.translate.instant('ERROR_HANDLER.NOT_FOUND');
    if (error?.status === 409) return this.translate.instant('ERROR_HANDLER.CONFLICT');
    if (error?.status === 422) return this.translate.instant('ERROR_HANDLER.VALIDATION');
    if (error?.status === 429) return this.translate.instant('ERROR_HANDLER.RATE_LIMIT');
    if (error?.status === 500) return this.translate.instant('ERROR_HANDLER.SERVER_ERROR');

    return (
      error?.error?.detail ||
      error?.error?.message ||
      error?.message ||
      this.translate.instant('ERROR_HANDLER.FALLBACK')
    );
  }

  private push(message: string, type: ErrorMessage['type'], autoClearMs: number): string {
    const id = `msg-${Date.now()}-${Math.random().toString(36).slice(2, 9)}`;
    this._errors.update((list) => [...list, { id, message, type, timestamp: new Date() }]);
    if (autoClearMs > 0) {
      setTimeout(() => this.removeError(id), autoClearMs);
    }
    return id;
  }
}
