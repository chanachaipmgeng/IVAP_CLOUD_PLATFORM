import { Injectable, inject } from '@angular/core';
import { CanDeactivate } from '@angular/router';
import { Observable, of } from 'rxjs';
import { map } from 'rxjs/operators';
import { MatDialog } from '@angular/material/dialog';
import { TranslateService } from '@ngx-translate/core';
import { ConfirmDialogComponent } from '../../shared/components/confirm-dialog/confirm-dialog.component';
import { APP_M3_DIALOG_DEFAULTS } from '../dialog/app-dialog-defaults';

export interface CanComponentDeactivate {
  canDeactivate: () => Observable<boolean> | Promise<boolean> | boolean;
}

@Injectable({
  providedIn: 'root'
})
export class UnsavedChangesGuard implements CanDeactivate<CanComponentDeactivate> {
  private dialog = inject(MatDialog);
  private translate = inject(TranslateService);

  canDeactivate(component: CanComponentDeactivate): Observable<boolean> | Promise<boolean> | boolean {
    if (component.canDeactivate ? component.canDeactivate() : true) {
      return true;
    }

    const dialogRef = this.dialog.open(ConfirmDialogComponent, {
      ...APP_M3_DIALOG_DEFAULTS,
      data: {
        title: this.translate.instant('UNSAVED.TITLE'),
        message: this.translate.instant('UNSAVED.MSG'),
        confirmText: this.translate.instant('UNSAVED.LEAVE'),
        cancelText: this.translate.instant('UNSAVED.STAY'),
        color: 'warn',
        icon: 'warning'
      }
    });

    return dialogRef.afterClosed().pipe(map(result => result === true));
  }
}
