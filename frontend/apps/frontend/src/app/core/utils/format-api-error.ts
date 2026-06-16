/** Normalize FastAPI / HttpClient error payloads for toasts and snackbars. */
export function formatApiError(err: unknown, fallback = 'Request failed'): string {
  if (err == null) return fallback;
  if (typeof err === 'string') return err;

  const body =
    typeof err === 'object' && err !== null && 'error' in err
      ? (err as { error?: unknown }).error
      : err;

  if (typeof body === 'string') return body;

  if (body && typeof body === 'object') {
    const rec = body as Record<string, unknown>;
    const detail = rec['detail'] ?? rec['message'];
    if (typeof detail === 'string') return detail;
    if (Array.isArray(detail)) {
      const parts = detail
        .map((item) => {
          if (typeof item === 'string') return item;
          if (item && typeof item === 'object' && 'msg' in item) {
            return String((item as { msg: string }).msg);
          }
          return String(item);
        })
        .filter(Boolean);
      if (parts.length) return parts.join('; ');
    }
    if (detail && typeof detail === 'object' && 'msg' in detail) {
      return String((detail as { msg: string }).msg);
    }
  }

  if (err instanceof Error && err.message) return err.message;

  try {
    return JSON.stringify(body ?? err);
  } catch {
    return fallback;
  }
}
