import { HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';
import { ToastrService } from 'ngx-toastr';
import { catchError, throwError } from 'rxjs';

/**
 * Global HTTP error interceptor — จัดการ error ซ้ำกลางทั้งแอป
 * (ใช้ร่วมกับ authInterceptor — auth จัดเฉพาะ 401)
 *
 * Throttle: ไม่แสดง toast ซ้ำภายใน 4 วินาที สำหรับ error เดียวกัน
 */
let lastErrorToastAt = 0;
const ERROR_TOAST_THROTTLE_MS = 4000;

export const errorInterceptor: HttpInterceptorFn = (req, next) => {
  const toastr = inject(ToastrService);

  return next(req).pipe(
    catchError((error) => {
      // 401 จัดการใน authInterceptor แล้ว — ข้ามที่นี่
      if (error.status === 401) {
        return throwError(() => error);
      }

      const now = Date.now();
      const shouldToast = now - lastErrorToastAt >= ERROR_TOAST_THROTTLE_MS;

      switch (error.status) {
        case 0:
          if (shouldToast) {
            lastErrorToastAt = now;
            toastr.error(
              'ไม่สามารถเชื่อมต่อกับเซิร์ฟเวอร์ได้ กรุณาตรวจสอบการเชื่อมต่ออินเทอร์เน็ต',
              'ไม่สามารถเชื่อมต่อ',
              { timeOut: 6000, progressBar: true },
            );
          }
          break;

        case 429:
          if (shouldToast) {
            lastErrorToastAt = now;
            toastr.warning(
              'คำขอถี่เกินไป กรุณารอสักครู่แล้วลองใหม่',
              'จำกัดคำขอ',
              { timeOut: 5000, progressBar: true },
            );
          }
          break;

        case 500:
        case 502:
        case 503:
        case 504:
          if (shouldToast) {
            lastErrorToastAt = now;
            toastr.error(
              'เซิร์ฟเวอร์เกิดข้อผิดพลาด กรุณาลองใหม่ภายหลัง',
              'ข้อผิดพลาดของเซิร์ฟเวอร์',
              { timeOut: 6000, progressBar: true },
            );
          }
          break;

        // 400, 403, 404, 409, 422 — ปล่อยให้ component จัดการ (มีข้อความเฉพาะเจาะจง)
        default:
          break;
      }

      return throwError(() => error);
    }),
  );
};
