/** URL ที่น่าจะเป็น HLS master / media playlist (.m3u8) */
export function isHlsManifestUrl(url: string): boolean {
  const base = url.trim().split(/[?#]/)[0].toLowerCase();
  return base.endsWith('.m3u8');
}
