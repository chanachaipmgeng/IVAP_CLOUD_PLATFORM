import { Injector } from '@angular/core';
import { ToastrService } from 'ngx-toastr';
import { TranslateService } from '@ngx-translate/core';

import { GlobalErrorHandler } from './global-error-handler';

function makeHandler() {
  const toastr = { error: vi.fn(), warning: vi.fn() };
  const translate = { instant: (k: string) => k };
  const injector = {
    get: (token: unknown) => (token === ToastrService ? toastr : translate),
  } as unknown as Injector;
  return { handler: new GlobalErrorHandler(injector), toastr };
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
