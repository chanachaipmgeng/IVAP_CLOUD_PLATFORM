import { Component, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed, toObservable, toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute } from '@angular/router';
import { distinctUntilChanged, map } from 'rxjs/operators';
import { MatTableModule } from '@angular/material/table';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatChipsModule } from '@angular/material/chips';
import { MatDialog } from '@angular/material/dialog';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { ToastrService } from 'ngx-toastr';
import { APP_DIALOG_DEFAULTS } from '../../core/dialog/app-dialog-defaults';
import { AIModelService } from '../../core/services/ai-model.service';
import { TokenService } from '../../core/services/token.service';
import { AIModelResponse } from '../../core/models';
import {
  AIModelDialogComponent,
  AIModelDialogPayload,
} from '../superadmin/global-models/ai-model-dialog.component';

@Component({
  selector: 'app-company-ai-models',
  standalone: true,
  imports: [MatTableModule, MatButtonModule, MatIconModule, MatChipsModule, TranslateModule],
  templateUrl: './company-ai-models.component.html',
})
export class CompanyAiModelsComponent {
  private aiModelService = inject(AIModelService);
  private dialog = inject(MatDialog);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);
  private tokenService = inject(TokenService);
  private route = inject(ActivatedRoute);

  models = signal<AIModelResponse[]>([]);
  displayedColumns = ['name', 'model_type', 'version', 'is_active', 'actions'];

  /** จาก URL — อัปเดตเมื่อ superadmin สลับ ``?company_id=`` */
  private queryCompanyId = toSignal(
    this.route.queryParamMap.pipe(map((m) => m.get('company_id')?.trim() || null)),
    { initialValue: this.route.snapshot.queryParamMap.get('company_id')?.trim() || null },
  );

  /** superadmin ต้องมี ``?company_id=`` (tenantGuard); company_admin ใช้จาก JWT ถ้าไม่มี query */
  resolvedCompanyId = computed(() => {
    const q = this.queryCompanyId();
    if (q) return q;
    return this.tokenService.getCompanyId() ?? undefined;
  });

  constructor() {
    toObservable(this.resolvedCompanyId)
      .pipe(distinctUntilChanged(), takeUntilDestroyed())
      .subscribe(() => this.loadModels());
  }

  loadModels(): void {
    const cid = this.resolvedCompanyId();
    this.aiModelService.listForCompany(cid).subscribe({
      next: (data) => this.models.set(data),
      error: (err) =>
        this.toastr.error(
          err.error?.detail || this.translate.instant('TOAST.ERROR'),
          this.translate.instant('TOAST.ERROR'),
        ),
    });
  }

  openDialog(model: AIModelResponse): void {
    const payload: AIModelDialogPayload = {
      model,
      mode: 'tenant',
      apiCompanyId: this.resolvedCompanyId() ?? null,
    };
    this.dialog
      .open(AIModelDialogComponent, { ...APP_DIALOG_DEFAULTS, data: payload })
      .afterClosed()
      .subscribe((result) => {
        if (result) this.loadModels();
      });
  }
}
