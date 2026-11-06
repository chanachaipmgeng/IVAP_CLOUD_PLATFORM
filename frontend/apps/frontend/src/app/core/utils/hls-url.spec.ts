import { isHlsManifestUrl } from './hls-url';

describe('isHlsManifestUrl', () => {
  it('detects m3u8 with query/hash', () => {
    expect(isHlsManifestUrl('https://x/a.m3u8')).toBe(true);
    expect(isHlsManifestUrl(' /path/index.m3u8?token=1 ')).toBe(true);
    expect(isHlsManifestUrl('https://x/a.mp4')).toBe(false);
  });
});
