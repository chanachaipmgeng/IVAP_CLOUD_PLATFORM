import { TestBed } from '@angular/core/testing';
import { of, throwError } from 'rxjs';

import { CompanyStore } from './company.store';
import { CompanyService } from '../services/company.service';
import { CompanyResponse } from '../models';

function company(over: Partial<CompanyResponse> = {}): CompanyResponse {
  return { id: 'c1', name: 'Acme', is_active: true, ...over } as CompanyResponse;
}

describe('CompanyStore', () => {
  let companyService: { list: ReturnType<typeof vi.fn> };

  function setup() {
    TestBed.configureTestingModule({
      providers: [{ provide: CompanyService, useValue: companyService }],
    });
    return TestBed.inject(CompanyStore);
  }

  beforeEach(() => {
    companyService = { list: vi.fn() };
  });

  it('load fetches, stores rows, and marks the cache fresh', () => {
    companyService.list.mockReturnValue(of([company(), company({ id: 'c2', is_active: false })]));
    const store = setup();

    store.load();

    expect(companyService.list).toHaveBeenCalledTimes(1);
    expect(store.companies().length).toBe(2);
    expect(store.activeCount()).toBe(1);
    expect(store.isCacheFresh()).toBe(true);
    expect(store.loading()).toBe(false);
  });

  it('load is skipped while the cache is fresh, unless forced', () => {
    companyService.list.mockReturnValue(of([company()]));
    const store = setup();

    store.load();
    store.load(); // cache still fresh → no second call
    expect(companyService.list).toHaveBeenCalledTimes(1);

    store.load(true); // forced
    expect(companyService.list).toHaveBeenCalledTimes(2);
  });

  it('invalidate re-opens the cache so the next load refetches', () => {
    companyService.list.mockReturnValue(of([company()]));
    const store = setup();

    store.load();
    store.invalidate();
    expect(store.isCacheFresh()).toBe(false);
    store.load();
    expect(companyService.list).toHaveBeenCalledTimes(2);
  });

  it('load error clears loading and does not mark the cache fresh', () => {
    companyService.list.mockReturnValue(throwError(() => new Error('nope')));
    const store = setup();

    store.load();

    expect(store.loading()).toBe(false);
    expect(store.isCacheFresh()).toBe(false);
    expect(store.companies()).toEqual([]);
  });

  it('currentCompany resolves the selected id', () => {
    companyService.list.mockReturnValue(of([company(), company({ id: 'c2', name: 'Beta' })]));
    const store = setup();
    store.load();

    expect(store.currentCompany()).toBeNull();
    store.setCurrent('c2');
    expect(store.currentCompany()?.name).toBe('Beta');
    store.setCurrent(null);
    expect(store.currentCompany()).toBeNull();
  });

  it('upsert inserts a new company and updates an existing one', () => {
    companyService.list.mockReturnValue(of([company()]));
    const store = setup();
    store.load();

    store.upsert(company({ id: 'c1', name: 'Acme Renamed' }));
    expect(store.companies().length).toBe(1);
    expect(store.companies()[0].name).toBe('Acme Renamed');

    store.upsert(company({ id: 'c9', name: 'New Co' }));
    expect(store.companies().length).toBe(2);
  });

  it('remove drops a company by id', () => {
    companyService.list.mockReturnValue(of([company(), company({ id: 'c2' })]));
    const store = setup();
    store.load();

    store.remove('c1');
    expect(store.companies().map((c) => c.id)).toEqual(['c2']);
  });
});
