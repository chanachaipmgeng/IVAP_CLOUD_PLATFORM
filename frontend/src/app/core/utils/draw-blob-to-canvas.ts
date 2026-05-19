/**
 * ถอดรหัส blob รูป (JPEG จาก worker) แล้ววาดลง canvas ให้ขนาดตรงกับเฟรม
 */
export function drawBlobToCanvas(canvas: HTMLCanvasElement | null | undefined, blob: Blob): Promise<void> {
  if (!canvas) {
    return Promise.resolve();
  }
  return new Promise((resolve, reject) => {
    const url = URL.createObjectURL(blob);
    const img = new Image();
    img.onload = () => {
      const ctx = canvas.getContext('2d');
      if (canvas.width !== img.width) canvas.width = img.width;
      if (canvas.height !== img.height) canvas.height = img.height;
      ctx?.drawImage(img, 0, 0);
      URL.revokeObjectURL(url);
      resolve();
    };
    img.onerror = () => {
      URL.revokeObjectURL(url);
      reject(new Error('Failed to decode frame blob'));
    };
    img.src = url;
  });
}

export function clearCanvas2d(canvas: HTMLCanvasElement | null | undefined): void {
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  if (!ctx) return;
  ctx.clearRect(0, 0, canvas.width, canvas.height);
}
