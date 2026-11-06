import { isDirectHttpPlayableStream } from './camera-stream';

describe('isDirectHttpPlayableStream', () => {
  it('allows http(s) unless protocol is browser', () => {
    expect(isDirectHttpPlayableStream('https://cdn/x.mp4', 'http')).toBe(true);
    expect(isDirectHttpPlayableStream('rtsp://cam', 'rtsp')).toBe(false);
    expect(isDirectHttpPlayableStream('https://x', 'browser')).toBe(false);
  });
});
