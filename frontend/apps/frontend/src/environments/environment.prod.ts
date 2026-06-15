export const environment = {
  production: true,
  wsMaxRetries: 10,
  apiUrl: '/api/v1',
  staticUrl: '',
  /**
   * ว่าง = ใช้ origin เดียวกับหน้าเว็บ (nginx โปร็กซี่ `/snapshots`, `/clips` ไป API)
   * ตั้งเป็น `http://localhost:8000` เมื่อรัน `ng serve --configuration=production` โดยไม่มี reverse proxy
   */
  apiMediaOrigin: '' as string,
  get wsUrl(): string {
    const proto = globalThis.location?.protocol === 'https:' ? 'wss:' : 'ws:';
    const host = globalThis.location?.host ?? 'localhost';
    return `${proto}//${host}/api/v1/ws`;
  },
};
