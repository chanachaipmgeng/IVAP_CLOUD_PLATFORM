import { TestBed } from '@angular/core/testing';
import { ToastrService } from 'ngx-toastr';
import { TranslateService } from '@ngx-translate/core';

import { GlobalErrorHandler } from './global-error-handler';

function makeHandler() {
  const toastr = { error: vi.fn(), warning: vi.fn() };
  const translate = { instant: (k: string) => k };
  // GlobalErrorHandler uses inject(Injector) — build it inside TestBed's
  // injection context with the services it looks up stubbed out.
  TestBed.resetTestingModule();
  TestBed.configureTestingModule({
    providers: [
      { provide: ToastrService, useValue: toastr },
      { provide: TranslateService, useValue: translate },
    ],
  });
  const handler = TestBed.runInInjectionContext(() => new GlobalErrorHandler());
  return { handler, toastr };
}

describe('GlobalErrorHandler', () => {
  beforeEach(() => {
    vi.spyOn(console, 'error').mockImplementation(() => undefined);
    vi.spyOn(console, 'warn').mockImplementation(() => undefined);
  });
  afterEach(() => vi.restoreAllMocks());

  it('shows a generic error toast for an unexpected error', () => {
    const { handler, toastr } = makeHandler();
    handler.handleError(new Error('boom'));
    expect(toastr.error).toHaveBeenCalledWith(
      'ERROR.GENERIC_MESSAGE',
      'ERROR.GENERIC_TITLE',
      expect.anything(),
    );
  });

  it('swallows Angular framework noise (NG0/ExpressionChanged) without a toast', () => {
    const { handler, toastr } = makeHandler();
    handler.handleError(new Error('NG0200: ExpressionChangedAfterItHasBeenCheckedError'));
    expect(toastr.error).not.toHaveBeenCalled();
  });

  it('throttles repeat toasts within the window', () => {
    const { handler, toastr } = makeHandler();
    handler.handleError(new Error('first'));
    handler.handleError(new Error('second'));
    expect(toastr.error).toHaveBeenCalledTimes(1);
  });
});
