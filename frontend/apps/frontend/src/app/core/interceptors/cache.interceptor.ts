import { HttpContextToken, HttpInterceptorFn, HttpResponse } from '@angular/common/http';
import { of } from 'rxjs';
import { tap } from 'rxjs/operators';

export const BYPASS_CACHE = new HttpContextToken(() => false);
export const CACHE_TTL_MS = new HttpContextToken(() => 60_000); // Default 1 minute

interface CacheEntry {
  response: HttpResponse<unknown>;
  expiresAt: number;
}

const cache = new Map<string, CacheEntry>();

export const cacheInterceptor: HttpInterceptorFn = (req, next) => {
  // Only cache GET requests
  if (req.method !== 'GET') {
    return next(req);
  }

  // Check if caller wants to bypass cache
  if (req.context.get(BYPASS_CACHE)) {
    return next(req);
  }

  // Don't cache specific paths that shouldn't be cached globally
  const noCachePatterns = [
    /^\/api\/v1\/auth\//,
    /\/stream/,
    /\/ws/
  ];
  if (noCachePatterns.some(p => p.test(req.urlWithParams))) {
    return next(req);
  }

  const url = req.urlWithParams;
  const cached = cache.get(url);

  // Return cached response if valid
  if (cached && cached.expiresAt > Date.now()) {
    return of(cached.response.clone());
  }

  // Otherwise, clean up old entry if exists and make the request
  if (cached) {
    cache.delete(url);
  }

  const ttl = req.context.get(CACHE_TTL_MS);

  return next(req).pipe(
    tap(event => {
      if (event instanceof HttpResponse) {
        cache.set(url, {
          response: event.clone(),
          expiresAt: Date.now() + ttl
        });
      }
    })
  );
};

// Expose clear mechanism if needed by specific features
export const clearHttpCache = () => cache.clear();
export const evictHttpCache = (urlPartial: string) => {
  for (const key of cache.keys()) {
    if (key.includes(urlPartial)) {
      cache.delete(key);
    }
  }
};
