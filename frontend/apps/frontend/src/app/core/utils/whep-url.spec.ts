import { buildPipelineWhepUrl } from './whep-url';

describe('buildPipelineWhepUrl', () => {
  it('builds same-origin mediamtx whep URL when location exists', () => {
    expect(buildPipelineWhepUrl('')).toBe('');
    const url = buildPipelineWhepUrl('pipe 1');
    expect(url).toContain('/mediamtx/');
    expect(url).toContain('/whep');
  });
});
