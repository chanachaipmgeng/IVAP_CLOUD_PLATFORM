import { Component, inject, OnInit, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule } from '@angular/forms';
import { MatTableModule } from '@angular/material/table';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatPaginatorModule, PageEvent } from '@angular/material/paginator';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { DatePipe } from '@angular/common';
import { ToastrService } from 'ngx-toastr';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import {
  AuditLogEntry,
  SuperadminPlatformService,
} from '../../../core/services/superadmin-platform.service';

@Component({
  selector: 'app-audit-logs',
  standalone: true,
  imports: [
    ReactiveFormsModule,
    MatTableModule,
    MatButtonModule,
    MatIconModule,
    MatPaginatorModule,
    MatFormFieldModule,
    MatInputModule,
    DatePipe,
  ],
  templateUrl: './audit-logs.component.html',
})
export class AuditLogsComponent implements OnInit {
  private platform = inject(SuperadminPlatformService);
  private fb = inject(FormBuilder);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);

  filterForm = this.fb.group({
    company_id: [''],
    user_id: [''],
    action: [''],
    resource_type: [''],
  });

  displayedColumns = [
    'created_at',
    'action',
    'resource_type',
    'resource_id',
    'company_id',
    'user_id',
    'detail',
  ];
  items = signal<AuditLogEntry[]>([]);
  total = signal(0);
  pageSize = 50;
  pageIndex = signal(0);
  loading = signal(false);

  ngOnInit(): void {
    this.fetch();
  }

  fetch(): void {
    this.loading.set(true);
    const f = this.filterForm.getRawValue();
    this.platform
      .listAuditLogs({
        skip: this.pageIndex() * this.pageSize,
        limit: this.pageSize,
        company_id: f.company_id?.trim() || undefined,
        user_id: f.user_id?.trim() || undefined,
        action: f.action?.trim() || undefined,
        resource_type: f.resource_type?.trim() || undefined,
      })
      .subscribe({
        next: (res) => {
          this.items.set(res.items);
          this.total.set(res.total);
          this.loading.set(false);
        },
        error: (err) => {
          this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR'), this.translate.instant('TOAST.ERROR'));
          this.loading.set(false);
        },
      });
  }

  applyFilters(): void {
    this.pageIndex.set(0);
    this.fetch();
  }

  onPage(ev: PageEvent): void {
    this.pageIndex.set(ev.pageIndex);
    this.pageSize = ev.pageSize;
    this.fetch();
  }

  detailPreview(d: Record<string, unknown> | null): string {
    if (!d || Object.keys(d).length === 0) return '—';
    try {
      const s = JSON.stringify(d);
      return s.length > 80 ? `${s.slice(0, 80)}…` : s;
    } catch {
      return '—';
    }
  }
}
