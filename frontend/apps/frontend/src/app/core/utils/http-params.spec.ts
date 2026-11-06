import { HttpParams } from '@angular/common/http';

import {
  buildCompanyParams,
  buildEventFilterParams,
  buildFaceEventFilterParams,
} from './http-params';

describe('http-params helpers', () => {
  it('buildCompanyParams sets company_id when provided', () => {
    expect(buildCompanyParams().keys().length).toBe(0);
    expect(buildCompanyParams('c1').get('company_id')).toBe('c1');
    const base = new HttpParams().set('q', 'x');
    expect(buildCompanyParams('c2', base).get('q')).toBe('x');
  });

  it('buildEventFilterParams maps known filters', () => {
    const p = buildEventFilterParams({
      company_id: 'c',
      pipeline_id: 'p',
      camera_id: 'cam',
      event_type: 'ppe',
      status: 'pending',
      start_date: '2026-01-01',
      end_date: '2026-01-02',
      q: '  hello  ',
      skip: 10,
      limit: 20,
    });
    expect(p.get('q')).toBe('hello');
    expect(p.get('skip')).toBe('10');
    expect(p.get('limit')).toBe('20');
  });

  it('buildFaceEventFilterParams omits empty q', () => {
    const p = buildFaceEventFilterParams({ q: '   ', skip: 0 });
    expect(p.get('q')).toBeNull();
    expect(p.get('skip')).toBe('0');
  });
});
