import { browserIngestPath, parseBrowserFeedId } from './browser-feed';

describe('browser-feed', () => {
  it('parseBrowserFeedId accepts uuid feeds only', () => {
    expect(parseBrowserFeedId(null)).toBeNull();
    expect(parseBrowserFeedId('rtsp://x')).toBeNull();
    expect(parseBrowserFeedId('browser://not-uuid')).toBeNull();
    const id = '550e8400-e29b-41d4-a716-446655440000';
    expect(parseBrowserFeedId(`browser://${id}`)).toBe(id);
  });

  it('browserIngestPath builds route', () => {
    expect(browserIngestPath('abc')).toBe('/app/cameras/ingest/abc');
  });
});
