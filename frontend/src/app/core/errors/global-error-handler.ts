import { ErrorHandler, Injectable, Injector } from '@angular/core';
import { ToastrService } from 'ngx-toastr';

@Injectable()
export class GlobalErrorHandler implements ErrorHandler {
  constructor(private injector: Injector) {}

  /** Throttle — ไม่แสดง toast ซ้ำภายใน 3 วินาที */
  private lastToastAt = 0;
  private static readonly THROTTLE_MS = 3000;

  handleError(error: any): void {
    // Log ข้อมูลเต็มสำหรับ developer เท่านั้น
    console.error('GlobalErrorHandler caught an error:', error);

    // ข้ามข้อผิดพลาดที่ไม่ต้องแจ้งผู้ใช้
    const msg = error?.message ?? '';
    if (
      msg.includes('ExpressionChangedAfterItHasBeenCheckedError') ||
      msg.includes('Loading chunk') ||
      msg.includes('NG0') // Angular internal warnings
    ) {
      return;
    }

    const now = Date.now();
    if (now - this.lastToastAt < GlobalErrorHandler.THROTTLE_MS) {
      return; // throttle — ลด toast spam
    }
    this.lastToastAt = now;

    try {
      const toastr = this.injector.get(ToastrService);
      toastr.error(
        'เกิดข้อผิดพลาดในระบบ กรุณาลองใหม่อีกครั้ง',
        'ข้อผิดพลาด',
        {
          timeOut: 5000,
          progressBar: true,
          closeButton: true,
        },
      );
    } catch {
      // ToastrService อาจยังไม่พร้อมในช่วง bootstrap
    }
  }
}
