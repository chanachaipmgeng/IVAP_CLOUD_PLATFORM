import { HttpRequest, HttpHandlerFn, HttpEvent } from '@angular/common/http';
import { TestBed } from '@angular/core/testing';
import { ToastrService } from 'ngx-toastr';
import { TranslateService } from '@ngx-translate/core';
import { of, throwError } from 'rxjs';

import { errorInterceptor } from './error.interceptor';

function setup() {
  const toastr = { error: vi.fn(), warning: vi.fn() };
  TestBed.configureTestingModule({
    providers: [
      { provide: ToastrService, useValue: toastr },
      { provide: TranslateService, useValue: { instant: (k: string) => k } },
    ],
  });
  return { toastr };
}

function run(next: HttpHandlerFn) {
  return TestBed.runInInjectionContext(() =>
    errorInterceptor(new HttpRequest('GET', '/api/v1/events'), next),
  );
}

describe('errorInterceptor', () => {
  it('shows a server-error toast on 5xx', () => {
    const { toastr } = setup();
    const next = vi.fn<HttpHandlerFn>(() => throwError(() => ({ status: 500 })));
    run(next).subscribe({ error: () => undefined });
    expect(toastr.error).toHaveBeenCalledWith(
      'ERROR.SERVER_TOAST_MESSAGE',
      'ERROR.SERVER_TOAST_TITLE',
      expect.anything(),
    );
  });

  it('passes 401 through without a toast (auth interceptor owns it)', () => {
    const { toastr } = setup();
    const next = vi.fn<HttpHandlerFn>(() => throwError(() => ({ status: 401 })));
    run(next).subscribe({ error: () => undefined });
    expect(toastr.error).not.toHaveBeenCalled();
    expect(toastr.warning).not.toHaveBeenCalled();
  });

  it('does not toast on a successful response', () => {
    const { toastr } = setup();
    const next = vi.fn<HttpHandlerFn>((r) => of(r as unknown as HttpEvent<unknown>));
    run(next).subscribe();
    expect(toastr.error).not.toHaveBeenCalled();
  });
});
