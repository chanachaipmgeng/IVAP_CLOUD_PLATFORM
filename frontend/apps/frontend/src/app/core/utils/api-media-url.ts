import { environment } from '../../../environments/environment';

function stripTrailingSlash(s: string): string {
  return s.endsWith('/') ? s.slice(0, -1) : s;
}

function originFromHttpBase(s: string | undefined): string | null {
  const t = (s ?? '').trim();
  if (!t || !(t.startsWith('http://') || t.startsWith('https://'))) {
    return null;
  }
  try {
    return stripTrailingSlash(new URL(t).origin);
  } catch {
    return null;
  }
}

/**
 * ng serve (หน้า localhost คนละพอร์ตกับ API) + proxy.conf ที่ส่ง `/clips` `/snapshots` `/playground` ไป backend —
 * ใช้ origin เดียวกับแอปเพื่อให้สื่อโหลด same-origin (ลดปัญหา `<video>` / นโยบายข้าม origin)
 */
function localDevProxiedMediaOrigin(env: { apiUrl?: string }): string | null {
  if (typeof globalThis.location === 'undefined') return null;
  const loc = globalThis.location;
  const host = loc.hostname;
  if (host !== 'localhost' && host !== '127.0.0.1') return null;
  const api = (env.apiUrl ?? '').trim();
  if (!/^https?:\/\//i.test(api)) return null;
  try {
    const u = new URL(api);
    if (u.hostname !== 'localhost' && u.hostname !== '127.0.0.1') return null;
    const pageOrigin = stripTrailingSlash(loc.origin);
    if (u.origin === pageOrigin) return null;
    return pageOrigin;
  } catch {
    return null;
  }
}

/**
 * Origin ของ FastAPI สำหรับไฟล์ใต้ `/snapshots`, `/clips`, `/playground`
 *
 * ลำดับ: `apiMediaOrigin` → (dev localhost + API คนละพอร์ต → `location.origin` ผ่าน proxy) →
 * `staticUrl` → `apiUrl` (ถ้าเป็น URL เต็ม) →
 * `location.origin` เมื่อ `apiUrl` เป็น path (ng serve / nginx proxy `/snapshots`, `/clips`, …)
 */
export function getApiOrigin(): string {
  const env = environment as {
    apiUrl?: string;
    staticUrl?: string;
    apiMediaOrigin?: string;
  };

  const explicit = originFromHttpBase(env.apiMediaOrigin);
  if (explicit) return explicit;

  const devPageOrigin = localDevProxiedMediaOrigin(env);
  if (devPageOrigin) return devPageOrigin;

  const fromStatic = originFromHttpBase(env.staticUrl);
  if (fromStatic) return fromStatic;

  const fromApi = originFromHttpBase(env.apiUrl);
  if (fromApi) return fromApi;

  if (typeof globalThis.location !== 'undefined') {
    const origin = stripTrailingSlash(globalThis.location.origin);
    const apiPath = (env.apiUrl ?? '').trim();
    // Relative apiUrl (ng serve / nginx): `/snapshots` etc. are proxied on the page origin.
    if (apiPath.startsWith('/')) {
      return origin;
    }
    return origin;
  }
  return '';
}

function isProxiedApiMediaPath(pathname: string): boolean {
  return (
    pathname.startsWith('/snapshots/') ||
    pathname.startsWith('/clips/') ||
    pathname.startsWith('/playground/') ||
    pathname.startsWith('/camera-previews/') ||
    pathname.startsWith('/exports/') ||
    pathname.startsWith('/company-logos/') ||
    pathname.startsWith('/user-avatars/') ||
    pathname.startsWith('/tenant-sounds/') ||
    pathname.startsWith('/floor-plans/')
  );
}

/**
 * แปลง `snapshot_url` / `clip_url` / `annotated_image_url` (playground) จาก API ให้ `<img>` / `<video>` โหลดถูกที่
 */
export function resolveApiMediaUrl(url: string | null | undefined): string | null {
  if (url == null || typeof url !== 'string') return null;
  const raw = url.trim();
  if (!raw) return null;

  const apiOrigin = getApiOrigin();
  const withLeadingSlash = (p: string) => (p.startsWith('/') ? p : `/${p}`);

  if (/^https?:\/\//i.test(raw)) {
    let parsed: URL;
    try {
      parsed = new URL(raw);
    } catch {
      return raw;
    }
    if (!isProxiedApiMediaPath(parsed.pathname)) {
      return raw;
    }
    const locOrigin =
      typeof globalThis.location !== 'undefined' ? globalThis.location.origin : '';
    if (locOrigin && parsed.origin === locOrigin) {
      const base = apiOrigin || '';
      return `${base}${parsed.pathname}${parsed.search}${parsed.hash}`;
    }
    return raw;
  }

  const path = withLeadingSlash(raw);
  if (apiOrigin) {
    return `${apiOrigin}${path}`;
  }
  return path;
}
