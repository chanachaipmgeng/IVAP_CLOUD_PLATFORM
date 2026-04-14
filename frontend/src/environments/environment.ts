export const environment = {
  production: false,
  apiUrl: 'http://localhost:8000/api/v1',
  wsUrl: 'ws://localhost:8000/api/v1/ws',
  staticUrl: 'http://localhost:8000',
  /** ว่าง = คำนวณจาก staticUrl / apiUrl / พอร์ต dev — ใส่เมื่อ snapshot อยู่ host อื่น */
  apiMediaOrigin: '' as string,
};
