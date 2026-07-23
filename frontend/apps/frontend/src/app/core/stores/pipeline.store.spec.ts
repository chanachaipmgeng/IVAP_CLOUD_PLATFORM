import { TestBed } from '@angular/core/testing';
import { of, throwError } from 'rxjs';

import { PipelineStore } from './pipeline.store';
import { PipelineService } from '../services/pipeline.service';
import { PipelineHealthResponse, PipelineResponse } from '../models';

function pipeline(over: Partial<PipelineResponse> = {}): PipelineResponse {
  return { id: 'p1', status: 'stopped', ...over } as PipelineResponse;
}

function health(id: string, healthy: boolean): PipelineHealthResponse {
  return { pipeline_id: id, healthy } as PipelineHealthResponse;
}

describe('PipelineStore', () => {
  let pipelineService: {
    list: ReturnType<typeof vi.fn>;
    getHealthBatch: ReturnType<typeof vi.fn>;
  };

  function setup() {
    TestBed.configureTestingModule({
      providers: [{ provide: PipelineService, useValue: pipelineService }],
    });
    return TestBed.inject(PipelineStore);
  }

  beforeEach(() => {
    pipelineService = { list: vi.fn(), getHealthBatch: vi.fn() };
  });

  it('load stores items and computes running count + byId map', () => {
    pipelineService.list.mockReturnValue(
      of([pipeline({ id: 'p1', status: 'running' }), pipeline({ id: 'p2', status: 'stopped' })]),
    );
    const store = setup();

    store.load();

    expect(store.items().length).toBe(2);
    expect(store.running()).toBe(1);
    expect(store.byId()['p2'].status).toBe('stopped');
    expect(store.isListFresh()).toBe(true);
  });

  it('load respects the fresh cache and honours force', () => {
    pipelineService.list.mockReturnValue(of([pipeline()]));
    const store = setup();

    store.load();
    store.load();
    expect(pipelineService.list).toHaveBeenCalledTimes(1);

    store.load(undefined, true);
    expect(pipelineService.list).toHaveBeenCalledTimes(2);
  });

  it('load error clears loading without marking fresh', () => {
    pipelineService.list.mockReturnValue(throwError(() => new Error('x')));
    const store = setup();

    store.load();

    expect(store.loading()).toBe(false);
    expect(store.isListFresh()).toBe(false);
  });

  it('refreshHealth merges rows and computes healthyCount', () => {
    pipelineService.list.mockReturnValue(of([]));
    pipelineService.getHealthBatch.mockReturnValue(of([health('p1', true), health('p2', false)]));
    const store = setup();

    store.refreshHealth(['p1', 'p2']);

    expect(store.healthyCount()).toBe(1);
    expect(store.health()['p1'].healthy).toBe(true);
  });

  it('refreshHealth is a no-op for an empty id list', () => {
    const store = setup();
    store.refreshHealth([]);
    expect(pipelineService.getHealthBatch).not.toHaveBeenCalled();
  });

  it('refreshHealth keeps stale health on error', () => {
    pipelineService.list.mockReturnValue(of([]));
    pipelineService.getHealthBatch
      .mockReturnValueOnce(of([health('p1', true)]))
      .mockReturnValueOnce(throwError(() => new Error('flap')));
    const store = setup();

    store.refreshHealth(['p1']);
    store.refreshHealth(['p1']); // errors — previous health survives
    expect(store.health()['p1'].healthy).toBe(true);
  });

  it('setStatus updates a single pipeline status', () => {
    pipelineService.list.mockReturnValue(of([pipeline({ id: 'p1', status: 'stopped' })]));
    const store = setup();
    store.load();

    store.setStatus('p1', 'running');
    expect(store.byId()['p1'].status).toBe('running');
    expect(store.running()).toBe(1);
  });

  it('upsert inserts then updates in place', () => {
    pipelineService.list.mockReturnValue(of([pipeline({ id: 'p1' })]));
    const store = setup();
    store.load();

    store.upsert(pipeline({ id: 'p2', status: 'running' }));
    expect(store.items().length).toBe(2);

    store.upsert(pipeline({ id: 'p1', status: 'error' }));
    expect(store.items().length).toBe(2);
    expect(store.byId()['p1'].status).toBe('error');
  });

  it('remove drops the pipeline and its cached health', () => {
    pipelineService.list.mockReturnValue(of([pipeline({ id: 'p1' }), pipeline({ id: 'p2' })]));
    pipelineService.getHealthBatch.mockReturnValue(of([health('p1', true), health('p2', true)]));
    const store = setup();
    store.load();
    store.refreshHealth(['p1', 'p2']);

    store.remove('p1');

    expect(store.items().map((p) => p.id)).toEqual(['p2']);
    expect(store.health()['p1']).toBeUndefined();
    expect(store.healthyCount()).toBe(1);
  });

  it('invalidate forces the next load to refetch', () => {
    pipelineService.list.mockReturnValue(of([pipeline()]));
    const store = setup();
    store.load();
    store.invalidate();
    store.load();
    expect(pipelineService.list).toHaveBeenCalledTimes(2);
  });
});
