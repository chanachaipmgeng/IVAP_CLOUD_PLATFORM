import { Injectable } from '@angular/core';

// exceljs / jspdf are heavy (~hundreds of KB) and only needed when the user
// actually triggers an export, so they are loaded on demand via dynamic
// import() instead of being bundled into every page that injects this service.

@Injectable({ providedIn: 'root' })
export class ExportService {
  exportToCsv(data: Record<string, unknown>[], filename: string): void {
    if (!data.length) return;
    const keys = Object.keys(data[0]);
    const escape = (v: unknown): string => {
      const s = String(v ?? '');
      if (/[",\n\r]/.test(s)) return `"${s.replace(/"/g, '""')}"`;
      return s;
    };
    const lines = [
      keys.join(','),
      ...data.map((row) => keys.map((k) => escape(row[k])).join(',')),
    ];
    const blob = new Blob(['\uFEFF' + lines.join('\r\n')], {
      type: 'text/csv;charset=utf-8;',
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${filename}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  }

  async exportToExcel(
    data: Record<string, unknown>[],
    filename: string,
    sheetName = 'Sheet1',
  ): Promise<void> {
    const ExcelJS = await import('exceljs');
    const workbook = new ExcelJS.Workbook();
    const worksheet = workbook.addWorksheet(sheetName.slice(0, 31) || 'Sheet1');
    this.writeRows(worksheet, data);
    await this.downloadWorkbook(workbook, filename);
  }

  async exportToPDF(
    columns: string[],
    rows: (string | number)[][],
    filename: string,
    title: string,
  ): Promise<void> {
    const { default: jsPDF } = await import('jspdf');
    const { default: autoTable } = await import('jspdf-autotable');
    const doc = new jsPDF();
    doc.setFontSize(16);
    doc.text(title, 14, 20);
    doc.setFontSize(10);
    doc.text(`Generated: ${new Date().toLocaleString()}`, 14, 28);

    autoTable(doc, {
      head: [columns],
      body: rows,
      startY: 35,
      styles: { fontSize: 8 },
      headStyles: { fillColor: [99, 102, 241] },
    });

    doc.save(`${filename}.pdf`);
  }

  /** Multi-sheet workbook for executive analytics (one tab per dataset). */
  async exportAnalyticsWorkbook(
    sheets: { name: string; rows: Record<string, unknown>[] }[],
    filename: string,
  ): Promise<void> {
    const ExcelJS = await import('exceljs');
    const workbook = new ExcelJS.Workbook();
    for (const sheet of sheets) {
      const safe = sheet.name.replace(/[[\]:*?/\\]/g, '_').slice(0, 31) || 'Sheet';
      const rows = sheet.rows.length ? sheet.rows : [{ _note: 'No data' }];
      const worksheet = workbook.addWorksheet(safe);
      this.writeRows(worksheet, rows);
    }
    await this.downloadWorkbook(workbook, filename);
  }

  /** KPI table plus optional chart snapshots (PNG data URLs) on following pages. */
  async exportAnalyticsReportPdf(opts: {
    columns: string[];
    rows: (string | number)[][];
    filename: string;
    title: string;
    subtitleLines?: string[];
    chartSnapshots?: { label: string; dataUrl: string }[];
  }): Promise<void> {
    const { default: jsPDF } = await import('jspdf');
    const { default: autoTable } = await import('jspdf-autotable');
    const doc = new jsPDF();
    let y = 18;
    doc.setFontSize(16);
    doc.text(opts.title, 14, y);
    y += 8;
    doc.setFontSize(10);
    doc.setTextColor(100, 116, 139);
    doc.text(`Generated: ${new Date().toLocaleString()}`, 14, y);
    y += 7;
    for (const line of opts.subtitleLines ?? []) {
      doc.text(line, 14, y);
      y += 5;
    }
    doc.setTextColor(0, 0, 0);
    y += 4;
    autoTable(doc, {
      head: [opts.columns],
      body: opts.rows,
      startY: y,
      styles: { fontSize: 8 },
      headStyles: { fillColor: [99, 102, 241] },
    });
    const docExt = doc as { lastAutoTable?: { finalY: number } };
    let cursorY = (docExt.lastAutoTable?.finalY ?? y + 30) + 14;
    const pageW = doc.internal.pageSize.getWidth();
    const imgW = pageW - 28;
    const imgH = 72;
    for (const snap of opts.chartSnapshots ?? []) {
      if (!snap.dataUrl?.startsWith('data:image')) continue;
      if (cursorY + imgH + 20 > doc.internal.pageSize.getHeight()) {
        doc.addPage();
        cursorY = 16;
      }
      doc.setFontSize(11);
      doc.setTextColor(71, 85, 105);
      doc.text(snap.label, 14, cursorY);
      cursorY += 6;
      doc.setTextColor(0, 0, 0);
      try {
        doc.addImage(snap.dataUrl, 'PNG', 14, cursorY, imgW, imgH, undefined, 'FAST');
      } catch {
        /* skip invalid image */
      }
      cursorY += imgH + 12;
    }
    doc.save(`${opts.filename}.pdf`);
  }

  /** Write object rows as a header + value grid (same column order as Object.keys of first row). */
  private writeRows(
    worksheet: {
      addRow: (values: unknown[]) => unknown;
      getRow: (index: number) => { font: { bold?: boolean } };
      columns: { width?: number }[];
    },
    data: Record<string, unknown>[],
  ): void {
    if (!data.length) {
      worksheet.addRow([]);
      return;
    }
    const keys = Object.keys(data[0]);
    worksheet.addRow(keys);
    worksheet.getRow(1).font = { bold: true };
    for (const row of data) {
      worksheet.addRow(keys.map((k) => this.cellValue(row[k])));
    }
    worksheet.columns = keys.map((key) => ({
      width: Math.min(40, Math.max(12, key.length + 2)),
    }));
  }

  private cellValue(value: unknown): string | number | boolean | Date | null {
    if (value == null) return null;
    if (typeof value === 'string' || typeof value === 'number' || typeof value === 'boolean') {
      return value;
    }
    if (value instanceof Date) return value;
    return String(value);
  }

  private async downloadWorkbook(
    workbook: { xlsx: { writeBuffer: () => Promise<ArrayBuffer> } },
    filename: string,
  ): Promise<void> {
    const buffer = await workbook.xlsx.writeBuffer();
    const blob = new Blob([buffer], {
      type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${filename}.xlsx`;
    a.click();
    URL.revokeObjectURL(url);
  }
}
