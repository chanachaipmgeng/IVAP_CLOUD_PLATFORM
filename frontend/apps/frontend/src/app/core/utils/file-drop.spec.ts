import { allowFileDrop, filterFilesByAccept, isDragLeaveHost } from './file-drop';

describe('file-drop', () => {
  it('allowFileDrop prevents default and sets copy effect', () => {
    const dt = { dropEffect: 'move' };
    const event = {
      preventDefault: vi.fn(),
      stopPropagation: vi.fn(),
      dataTransfer: dt,
    } as unknown as DragEvent;
    allowFileDrop(event);
    expect(event.preventDefault).toHaveBeenCalled();
    expect(dt.dropEffect).toBe('copy');
  });

  it('isDragLeaveHost detects leaving the host', () => {
    const host = document.createElement('div');
    const child = document.createElement('span');
    host.appendChild(child);
    expect(
      isDragLeaveHost({ currentTarget: host, relatedTarget: child } as unknown as DragEvent),
    ).toBe(false);
    expect(
      isDragLeaveHost({ currentTarget: host, relatedTarget: null } as unknown as DragEvent),
    ).toBe(true);
    expect(
      isDragLeaveHost({ currentTarget: null, relatedTarget: null } as unknown as DragEvent),
    ).toBe(true);
  });

  it('filterFilesByAccept matches extension and mime tokens', () => {
    const files = [
      new File(['a'], 'a.jpg', { type: 'image/jpeg' }),
      new File(['b'], 'b.png', { type: 'image/png' }),
      new File(['c'], 'c.txt', { type: 'text/plain' }),
    ];
    expect(filterFilesByAccept(files, '.jpg,image/png', true).map((f) => f.name)).toEqual([
      'a.jpg',
      'b.png',
    ]);
    expect(filterFilesByAccept(files, 'image/*', false)).toHaveLength(1);
    expect(filterFilesByAccept(files, '', true)).toHaveLength(3);
  });
});
