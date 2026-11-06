import { formatApiError } from './format-api-error';

describe('formatApiError', () => {
  it('handles null, string, and Error', () => {
    expect(formatApiError(null)).toBe('Request failed');
    expect(formatApiError('boom')).toBe('boom');
    expect(formatApiError(new Error('x'))).toBe('x');
  });

  it('reads FastAPI detail string and array', () => {
    expect(formatApiError({ detail: 'nope' })).toBe('nope');
    expect(formatApiError({ error: { detail: 'nested' } })).toBe('nested');
    expect(formatApiError({ detail: ['a', { msg: 'b' }] })).toBe('a; b');
    expect(formatApiError({ detail: { msg: 'obj' } })).toBe('obj');
    expect(formatApiError({ message: 'm' })).toBe('m');
  });
});
