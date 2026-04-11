import { Injectable, inject, signal } from '@angular/core';
import { ToastrService } from 'ngx-toastr';

export interface ErrorMessage {
  id: string;
  message: string;
  type: 'error' | 'warning' | 'info' | 'success';
  timestamp: Date;
}

@Injectable({ providedIn: 'root' })
export class ErrorHandlerService {
  private toastr = inject(ToastrService);

  private _errors = signal<ErrorMessage[]>([]);
  readonly errors = this._errors.asReadonly();

  showError(message: string, duration = 5000): string {
    this.toastr.error(message, 'เกิดข้อผิดพลาด', { timeOut: duration });
    return this.push(message, 'error', duration);
  }

  showWarning(message: string, duration = 4000): string {
    this.toastr.warning(message, 'แจ้งเตือน', { timeOut: duration });
    return this.push(message, 'warning', duration);
  }

  showInfo(message: string, duration = 3000): string {
    this.toastr.info(message, 'ข้อมูล', { timeOut: duration });
    return this.push(message, 'info', duration);
  }

  showSuccess(message: string, duration = 3000): string {
    this.toastr.success(message, 'สำเร็จ', { timeOut: duration });
    return this.push(message, 'success', duration);
  }

  handleApiError(error: any): string {
    const message = this.resolveMessage(error);
    return this.showError(message);
  }

  handleApiSuccess(message = 'ดำเนินการสำเร็จ'): string {
    return this.showSuccess(message);
  }

  removeError(id: string): void {
    this._errors.update((list) => list.filter((e) => e.id !== id));
  }

  clearAll(): void {
    this._errors.set([]);
  }

  private resolveMessage(error: any): string {
    if (error?.status === 0)
      return 'ไม่สามารถเชื่อมต่อกับ server ได้ กรุณาตรวจสอบการเชื่อมต่ออินเทอร์เน็ต';
    if (error?.status === 401) return 'กรุณาเข้าสู่ระบบใหม่';
    if (error?.status === 403) return 'คุณไม่มีสิทธิ์เข้าถึงข้อมูลนี้';
    if (error?.status === 404) return 'ไม่พบข้อมูลที่ต้องการ';
    if (error?.status === 409) return 'ข้อมูลซ้ำกันในระบบ';
    if (error?.status === 422) return 'ข้อมูลไม่ถูกต้อง กรุณาตรวจสอบอีกครั้ง';
    if (error?.status === 429) return 'คำขอถี่เกินไป กรุณารอสักครู่';
    if (error?.status === 500) return 'เกิดข้อผิดพลาดในระบบ กรุณาลองใหม่ภายหลัง';

    return (
      error?.error?.detail ||
      error?.error?.message ||
      error?.message ||
      'เกิดข้อผิดพลาดในการดำเนินการ'
    );
  }

  private push(message: string, type: ErrorMessage['type'], autoClearMs: number): string {
    const id = `msg-${Date.now()}-${Math.random().toString(36).slice(2, 9)}`;
    this._errors.update((list) => [...list, { id, message, type, timestamp: new Date() }]);
    if (autoClearMs > 0) {
      setTimeout(() => this.removeError(id), autoClearMs);
    }
    return id;
  }
}
