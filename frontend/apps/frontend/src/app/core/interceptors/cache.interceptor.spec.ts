import { TestBed } from '@angular/core/testing';
import { HttpClient, provideHttpClient, withInterceptors } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { cacheInterceptor, clearHttpCache } from './cache.interceptor';

describe('cacheInterceptor', () => {
  let http: HttpClient;
  let ctrl: HttpTestingController;

  beforeEach(() => {
    clearHttpCache();
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(withInterceptors([cacheInterceptor])),
        provideHttpClientTesting(),
      ],
    });
    http = TestBed.inject(HttpClient);
    ctrl = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    ctrl.verify();
    clearHttpCache();
  });

  it('serves repeated GETs from cache within the TTL', () => {
    const results: unknown[] = [];
    http.get('/api/v1/locations').subscribe((r) => results.push(r));
    ctrl.expectOne('/api/v1/locations').flush([{ name: 'A' }]);

    // Second GET must NOT hit the backend.
    http.get('/api/v1/locations').subscribe((r) => results.push(r));
    ctrl.expectNone('/api/v1/locations');
    expect(results).toEqual([[{ name: 'A' }], [{ name: 'A' }]]);
  });

  it('invalidates the resource family after a successful mutation', () => {
    http.get('/api/v1/locations').subscribe();
    ctrl.expectOne('/api/v1/locations').flush([{ name: 'A' }]);

    // Mutation on a member of the family (nested path) …
    http.post('/api/v1/locations', { name: 'B' }).subscribe();
    ctrl.expectOne('/api/v1/locations').flush({ name: 'B' }, { status: 201, statusText: 'Created' });

    // … so the next GET goes back to the server and sees fresh data.
    const results: unknown[] = [];
    http.get('/api/v1/locations').subscribe((r) => results.push(r));
    ctrl.expectOne('/api/v1/locations').flush([{ name: 'A' }, { name: 'B' }]);
    expect(results).toEqual([[{ name: 'A' }, { name: 'B' }]]);
  });

  it('nested mutation paths evict the whole family cache', () => {
    http.get('/api/v1/locations').subscribe();
    ctrl.expectOne('/api/v1/locations').flush([{ name: 'A' }]);

    http.post('/api/v1/locations/123/floor-plan', {}).subscribe();
    ctrl.expectOne('/api/v1/locations/123/floor-plan').flush({});

    http.get('/api/v1/locations').subscribe();
    ctrl.expectOne('/api/v1/locations').flush([]);
  });

  it('mutations do not evict unrelated resources', () => {
    http.get('/api/v1/cameras').subscribe();
    ctrl.expectOne('/api/v1/cameras').flush([{ name: 'cam' }]);

    http.post('/api/v1/locations', { name: 'B' }).subscribe();
    ctrl.expectOne('/api/v1/locations').flush({});

    // Cameras cache untouched → served without a request.
    http.get('/api/v1/cameras').subscribe();
    ctrl.expectNone('/api/v1/cameras');
  });
});
