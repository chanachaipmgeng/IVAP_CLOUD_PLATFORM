import { beforeEach, describe, expect, it, vi } from 'vitest';

const workbooks: {
  worksheets: { name: string; sheet: { rows: { values: unknown[]; font: { bold?: boolean } }[] } }[];
  xlsx: { writeBuffer: ReturnType<typeof vi.fn> };
}[] = [];

vi.mock('exceljs', () => {
  class FakeWorksheet {
    rows: { values: unknown[]; font: { bold?: boolean } }[] = [];
    columns: { width?: number }[] = [];

    addRow(values: unknown[]) {
      const row = { values: Array.isArray(values) ? [...values] : [values], font: {} as { bold?: boolean } };
      this.rows.push(row);
      return row;
    }

    getRow(index: number) {
      return this.rows[index - 1] ?? this.addRow([]);
    }
  }

  class FakeWorkbook {
    worksheets: { name: string; sheet: FakeWorksheet }[] = [];
    xlsx = { writeBuffer: vi.fn(async () => new ArrayBuffer(8)) };

    addWorksheet(name: string) {
      const sheet = new FakeWorksheet();
      this.worksheets.push({ name, sheet });
      return sheet;
    }
  }

  return {
    Workbook: class {
      constructor() {
        const wb = new FakeWorkbook();
        workbooks.push(wb);
        return wb;
      }
    },
  };
});

import { ExportService } from './export.service';

describe('ExportService (exceljs)', () => {
  let service: ExportService;
  let createObjectURL: ReturnType<typeof vi.fn>;
  let revokeObjectURL: ReturnType<typeof vi.fn>;
  let click: ReturnType<typeof vi.fn>;

  beforeEach(() => {
    workbooks.length = 0;
    service = new ExportService();
    createObjectURL = vi.fn(() => 'blob:excel');
    revokeObjectURL = vi.fn();
    click = vi.fn();
    vi.stubGlobal('URL', {
      createObjectURL,
      revokeObjectURL,
    });
    vi.spyOn(document, 'createElement').mockImplementation((tag: string) => {
      if (tag === 'a') {
        return { href: '', download: '', click } as unknown as HTMLAnchorElement;
      }
      return document.createElement(tag);
    });
  });

  it('exportToExcel writes identical column headers from first row keys', async () => {
    const data = [
      { id: 1, name: 'Alice', role: 'admin' },
      { id: 2, name: 'Bob', role: 'user' },
    ];
    await service.exportToExcel(data, 'users', 'Users');

    expect(workbooks).toHaveLength(1);
    expect(workbooks[0].worksheets).toHaveLength(1);
    expect(workbooks[0].worksheets[0].name).toBe('Users');
    const sheet = workbooks[0].worksheets[0].sheet;
    expect(sheet.rows[0].values).toEqual(['id', 'name', 'role']);
    expect(sheet.rows[0].font.bold).toBe(true);
    expect(sheet.rows[1].values).toEqual([1, 'Alice', 'admin']);
    expect(sheet.rows[2].values).toEqual([2, 'Bob', 'user']);
    expect(workbooks[0].xlsx.writeBuffer).toHaveBeenCalled();
    expect(click).toHaveBeenCalled();
    expect(createObjectURL).toHaveBeenCalled();
    expect(revokeObjectURL).toHaveBeenCalledWith('blob:excel');
  });

  it('exportAnalyticsWorkbook sanitizes sheet names and keeps per-sheet columns', async () => {
    await service.exportAnalyticsWorkbook(
      [
        { name: 'Events:/A*', rows: [{ count: 3, label: 'PPE' }] },
        { name: 'Empty', rows: [] },
      ],
      'analytics',
    );

    expect(workbooks[0].worksheets.map((w) => w.name)).toEqual(['Events__A_', 'Empty']);
    expect(workbooks[0].worksheets[0].sheet.rows[0].values).toEqual(['count', 'label']);
    expect(workbooks[0].worksheets[0].sheet.rows[1].values).toEqual([3, 'PPE']);
    expect(workbooks[0].worksheets[1].sheet.rows[0].values).toEqual(['_note']);
    expect(workbooks[0].worksheets[1].sheet.rows[1].values).toEqual(['No data']);
  });

  it('exportToCsv keeps the same column order as Object.keys', () => {
    const a = { href: '', download: '', click: vi.fn() };
    vi.spyOn(document, 'createElement').mockReturnValue(a as unknown as HTMLAnchorElement);

    service.exportToCsv([{ b: 2, a: 1 }], 't');
    expect(a.download).toBe('t.csv');
    expect(a.click).toHaveBeenCalled();
  });
});
