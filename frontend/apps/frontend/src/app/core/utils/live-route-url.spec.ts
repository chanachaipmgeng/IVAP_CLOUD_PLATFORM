import { isLiveHubSectionUrl, isLivePipelineStreamUrl } from './live-route-url';

describe('live-route-url', () => {
  it('detects hub vs pipeline stream URLs', () => {
    expect(isLiveHubSectionUrl('/app/live')).toBe(true);
    expect(isLiveHubSectionUrl('/app/live/overview')).toBe(true);
    expect(isLiveHubSectionUrl('/app/live/wall?x=1')).toBe(true);
    expect(isLiveHubSectionUrl('/app/live/p-1')).toBe(false);

    expect(isLivePipelineStreamUrl('/app/live/p-1')).toBe(true);
    expect(isLivePipelineStreamUrl('/app/live/playback')).toBe(false);
    expect(isLivePipelineStreamUrl('/app/cameras')).toBe(false);
  });
});
