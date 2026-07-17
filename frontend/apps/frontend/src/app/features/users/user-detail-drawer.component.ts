import { DatePipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, input, output } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { TranslateModule } from '@ngx-translate/core';
import { UserResponse } from '@app/core/models';
import { SideDrawerComponent } from '@app/shared/components/side-drawer/side-drawer.component';
import { userAvatarUrl, userInitials } from '@app/core/utils/user-avatar-url';

@Component({
  selector: 'app-user-detail-drawer',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [DatePipe, MatButtonModule, MatIconModule, TranslateModule, SideDrawerComponent],
  template: `
    <app-side-drawer
      [open]="open()"
      titleKey="USERS.DETAIL_TITLE"
      icon="badge"
      (closed)="closed.emit()"
    >
      @if (user(); as u) {
        <div class="flex flex-col gap-5">
          <div class="flex flex-col items-center text-center gap-3 pb-4 border-b" style="border-color: var(--border-color);">
            <div
              class="w-24 h-24 rounded-2xl overflow-hidden border flex items-center justify-center"
              style="border-color: var(--border-color); background: color-mix(in srgb, var(--accent-cyan) 10%, transparent);"
            >
              @if (avatarUrl(u); as src) {
                <img [src]="src" [alt]="u.full_name" class="w-full h-full object-cover" />
              } @else {
                <span class="text-3xl font-semibold" style="color: var(--accent-cyan);">{{ initials(u.full_name) }}</span>
              }
            </div>
            <div>
              <h3 class="text-lg font-semibold m-0" style="color: var(--text-primary);">{{ u.full_name }}</h3>
              <p class="text-sm m-0 mt-1" style="color: var(--text-muted);">{{ u.email }}</p>
            </div>
            <div class="flex flex-wrap justify-center gap-2">
              <span
                class="px-2.5 py-1 rounded-full text-xs font-medium"
                [style.background]="roleChipStyle(u).background"
                [style.color]="roleChipStyle(u).color"
                [style.border]="roleChipStyle(u).border"
              >
                {{ roleLabel(u) }}
              </span>
              <span
                class="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-medium"
                [class]="u.is_active ? 'status-live' : 'status-offline'"
              >
                {{ u.is_active ? ('COMMON.ACTIVE' | translate) : ('COMMON.INACTIVE' | translate) }}
              </span>
              @if (u.has_face_enrolled) {
                <span class="ivap-stat-chip ivap-stat-chip--green !px-2 !py-0.5 !text-xs">
                  <mat-icon class="!text-sm !w-4 !h-4">check_circle</mat-icon>
                  {{ 'USERS.ENROLLED' | translate }}
                </span>
              }
            </div>
          </div>

          <section>
            <h4 class="text-[10px] font-semibold uppercase tracking-wider m-0 mb-3" style="color: var(--text-muted);">
              {{ 'USERS.SECTION_EMPLOYEE' | translate }}
            </h4>
            <dl class="grid grid-cols-1 gap-2 text-sm m-0">
              @for (row of detailRows(u); track row.labelKey) {
                <div class="glass-inset-row rounded-lg px-3 py-2 flex justify-between gap-3">
                  <dt class="m-0 shrink-0" style="color: var(--text-muted);">{{ row.labelKey | translate }}</dt>
                  <dd class="m-0 text-right font-medium break-all" style="color: var(--text-primary);">{{ row.value }}</dd>
                </div>
              }
            </dl>
          </section>

          <section>
            <h4 class="text-[10px] font-semibold uppercase tracking-wider m-0 mb-3" style="color: var(--text-muted);">
              {{ 'USERS.SECTION_ACCOUNT' | translate }}
            </h4>
            <dl class="grid grid-cols-1 gap-2 text-sm m-0">
              @if (companyName()) {
                <div class="glass-inset-row rounded-lg px-3 py-2 flex justify-between gap-3">
                  <dt class="m-0" style="color: var(--text-muted);">{{ 'COMPANY_MGMT.COL_COMPANY' | translate }}</dt>
                  <dd class="m-0 font-medium text-right break-all" style="color: var(--text-primary);">{{ companyName() }}</dd>
                </div>
              }
              <div class="glass-inset-row rounded-lg px-3 py-2 flex justify-between gap-3">
                <dt class="m-0" style="color: var(--text-muted);">{{ 'USERS.CREATED_AT' | translate }}</dt>
                <dd class="m-0 font-medium" style="color: var(--text-primary);">{{ u.created_at | date: 'medium' }}</dd>
              </div>
              <div class="glass-inset-row rounded-lg px-3 py-2 flex justify-between gap-3">
                <dt class="m-0" style="color: var(--text-muted);">{{ 'USERS.UPDATED_AT' | translate }}</dt>
                <dd class="m-0 font-medium" style="color: var(--text-primary);">{{ u.updated_at | date: 'medium' }}</dd>
              </div>
            </dl>
          </section>
        </div>
      }

      <div footer class="flex flex-wrap gap-2 p-4 border-t" style="border-color: var(--border-color);">
        <button mat-flat-button color="primary" type="button" class="!rounded-xl" (click)="edit.emit()">
          <mat-icon class="mr-1">edit</mat-icon>
          {{ 'COMMON.EDIT' | translate }}
        </button>
        <button mat-stroked-button type="button" class="!rounded-xl" (click)="enrollFace.emit()">
          <mat-icon class="mr-1">face</mat-icon>
          {{ 'USERS.ENROLL_FACE' | translate }}
        </button>
        @if (user()?.is_active) {
          <button mat-stroked-button color="warn" type="button" class="!rounded-xl ml-auto" (click)="deactivate.emit()">
            <mat-icon class="mr-1">person_off</mat-icon>
            {{ 'USERS.DEACTIVATE' | translate }}
          </button>
        }
      </div>
    </app-side-drawer>
  `,
})
export class UserDetailDrawerComponent {
  readonly open = input(false);
  readonly user = input<UserResponse | null>(null);
  readonly roleLabelFn = input.required<(u: UserResponse) => string>();
  readonly roleChipStyleFn = input.required<
    (u: UserResponse) => { background: string; color: string; border: string }
  >();

  readonly closed = output<void>();
  readonly edit = output<void>();
  readonly enrollFace = output<void>();
  readonly deactivate = output<void>();
  readonly companyName = input<string | null>(null);

  avatarUrl(u: UserResponse): string | null {
    return userAvatarUrl(u);
  }

  initials(name: string): string {
    return userInitials(name);
  }

  roleLabel(u: UserResponse): string {
    return this.roleLabelFn()(u);
  }

  roleChipStyle(u: UserResponse): { background: string; color: string; border: string } {
    return this.roleChipStyleFn()(u);
  }

  detailRows(u: UserResponse): { labelKey: string; value: string }[] {
    const dash = '—';
    return [
      { labelKey: 'USERS.EMPLOYEE_ID', value: u.employee_id?.trim() || dash },
      { labelKey: 'USERS.PHONE', value: u.phone?.trim() || dash },
      { labelKey: 'USERS.DEPARTMENT', value: u.department?.trim() || dash },
      { labelKey: 'USERS.JOB_TITLE', value: u.job_title?.trim() || dash },
      { labelKey: 'USERS.NOTES', value: u.notes?.trim() || dash },
    ];
  }
}
