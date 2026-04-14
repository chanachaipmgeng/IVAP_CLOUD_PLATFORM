export const environment = {
  production: true,
  apiUrl: '/api/v1',
  staticUrl: '',
  get wsUrl(): string {
    const proto = globalThis.location?.protocol === 'https:' ? 'wss:' : 'ws:';
    const host = globalThis.location?.host ?? 'localhost';
    return `${proto}//${host}/api/v1/ws`;
  },
};
