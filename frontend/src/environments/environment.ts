export const environment = {
  production: false,
  /** Same-origin + ``proxy.conf.json`` → API (รวม WebSocket ``/api/v1/ws``) */
  apiUrl: '/api/v1',
  staticUrl: '',
  /** ว่าง = คำนวณจาก staticUrl / apiUrl / พอร์ต dev — ใส่เมื่อ snapshot อยู่ host อื่น */
  apiMediaOrigin: '' as string,
  get wsUrl(): string {
    if (typeof globalThis.location === 'undefined') {
      return 'ws://localhost:8000/api/v1/ws';
    }
    const proto = globalThis.location.protocol === 'https:' ? 'wss:' : 'ws:';
    return `${proto}//${globalThis.location.host}/api/v1/ws`;
  },
};
