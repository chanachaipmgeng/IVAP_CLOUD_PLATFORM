/** Shared drag-and-drop helpers for file pickers. */

export function allowFileDrop(event: DragEvent): void {
  event.preventDefault();
  event.stopPropagation();
  if (event.dataTransfer) {
    event.dataTransfer.dropEffect = 'copy';
  }
}

/** True when the pointer left the drop host (not a child). */
export function isDragLeaveHost(event: DragEvent): boolean {
  const related = event.relatedTarget as Node | null;
  const current = event.currentTarget as HTMLElement | null;
  if (!current) return true;
  return !related || !current.contains(related);
}

export function filterFilesByAccept(
  files: File[],
  accept: string,
  multiple: boolean,
): File[] {
  const tokens = accept
    .split(',')
    .map((t) => t.trim().toLowerCase())
    .filter(Boolean);
  if (tokens.length === 0) {
    return multiple ? files : files.slice(0, 1);
  }

  const matched = files.filter((file) => {
    const name = file.name.toLowerCase();
    const type = (file.type || '').toLowerCase();
    return tokens.some((tok) => {
      if (tok.startsWith('.')) {
        return name.endsWith(tok);
      }
      if (tok.endsWith('/*')) {
        const prefix = tok.slice(0, -1);
        return type.startsWith(prefix);
      }
      return type === tok;
    });
  });

  return multiple ? matched : matched.slice(0, 1);
}
