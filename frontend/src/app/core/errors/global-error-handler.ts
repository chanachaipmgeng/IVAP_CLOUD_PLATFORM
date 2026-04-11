import { ErrorHandler, Injectable, Injector } from '@angular/core';
import { ToastrService } from 'ngx-toastr';

@Injectable()
export class GlobalErrorHandler implements ErrorHandler {
  constructor(private injector: Injector) {}

  handleError(error: any): void {
    const toastr = this.injector.get(ToastrService);
    
    const message = error.message ? error.message : error.toString();
    console.error('GlobalErrorHandler caught an error:', error);
    
    toastr.error(message, 'Application Error', {
      timeOut: 5000,
      progressBar: true,
      closeButton: true,
    });
  }
}
