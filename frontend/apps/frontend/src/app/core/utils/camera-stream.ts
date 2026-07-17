/**
 * สตรีมที่เบราว์เซอร์เล่นผ่าน `<video src>` ได้โดยตรง (ไม่ผ่าน worker preview WS)
 * — เช่น MP4/MJPEG บน URL สาธารณะ https://…
 */
export function isDirectHttpPlayableStream(streamUrl: string, protocol: string): boolean {
  const p = (protocol ?? '').trim().toLowerCase();
  if (p === 'browser') return false;
  const u = (streamUrl ?? '').trim().toLowerCase();
  return u.startsWith('http://') || u.startsWith('https://');
}
