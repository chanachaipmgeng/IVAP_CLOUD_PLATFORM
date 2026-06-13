import { HttpClient, HttpResponse } from '@angular/common/http';
import { Component, inject, OnInit, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MAT_DIALOG_DATA, MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { MatSelectModule } from '@angular/material/select';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { ToastrService } from 'ngx-toastr';
import { EMPTY, from, of, throwError } from 'rxjs';
import { catchError, switchMap } from 'rxjs/operators';
import { EventResponse, UserResponse } from '../../core/models';
import { FaceEnrollApiResponse } from '../../core/models/user.model';
import { TokenService } from '../../core/services/token.service';
import { UserService } from '../../core/services/user.service';
import { resolveApiMediaUrl } from '../../core/utils/api-media-url';
import { unknownFaceDetectionCount } from '../../core/utils/face-matches-summary';
import { IvapFormFieldDirective } from '../../shared/components/ivap-form-field/ivap-form-field.directive';

export interface EventFaceAssignDialogData {
  event: EventResponse;
}

@Component({
  selector: 'app-event-face-assign-dialog',
  standalone: true,
  host: { class: 'ivap-m3-native block' },
  imports: [
    MatDialogModule,
    MatButtonModule,
    ReactiveFormsModule,
    MatFormFieldModule,
    MatInputModule,
    MatSelectModule,
    MatProgressSpinnerModule,
    TranslateModule,
    IvapFormFieldDirective,
  ],
  template: `
    <h2 mat-dialog-title style="color: var(--text-primary);">{{ 'EVENTS.FACE_ASSIGN_TITLE' | translate }}</h2>
    <mat-dialog-content class="!max-h-[min(80vh,720px)] flex flex-col gap-3">
      <p class="text-sm" style="color: var(--text-secondary);">{{ 'EVENTS.FACE_ASSIGN_DESC' | translate }}</p>
      @if (unknownFaceCount > 1) {
        <p class="text-xs rounded-lg px-2 py-1.5" style="background: rgba(234, 179, 8, 0.12); color: var(--text-secondary);">
          {{ 'EVENTS.FACE_ASSIGN_MULTI_WARN' | translate }}
        </p>
      }
      @if (snapshotDisplayUrl) {
        <div class="rounded-lg overflow-hidden cyber-border flex justify-center p-1" style="background: var(--bg-input);">
          <img [src]="snapshotDisplayUrl" alt="" class="max-h-40 w-full object-contain" />
        </div>
      }

      <div class="space-y-2">
        <p class="text-[10px] uppercase font-semibold tracking-wider" style="color: var(--text-muted);">
          {{ 'EVENTS.FACE_ASSIGN_EXISTING_LABEL' | translate }}
        </p>
        @if (usersLoading()) {
          <div class="flex justify-center py-4">
            <mat-spinner diameter="32" />
          </div>
        } @else {
          <mat-form-field ivapField="form" subscriptSizing="dynamic" appearance="outline" class="w-full">
            <mat-label>{{ 'EVENTS.FACE_ASSIGN_SELECT_USER' | translate }}</mat-label>
            <mat-select [formControl]="existingUserControl">
              @for (u of users(); track u.id) {
                <mat-option [value]="u.id">{{ u.full_name }} ({{ u.email }})</mat-option>
              }
            </mat-select>
          </mat-form-field>
          <button
            mat-flat-button
            type="button"
            class="w-full !rounded-xl"
            style="background: linear-gradient(135deg, var(--accent-cyan), var(--accent-blue)) !important; color: white !important;"
            [disabled]="existingUserControl.invalid || savingExisting()"
            (click)="enrollExistingUser()"
          >
            @if (savingExisting()) {
              <mat-spinner diameter="20" class="inline-block align-middle mr-2" />
            }
            {{ 'EVENTS.FACE_ASSIGN_ENROLL_EXISTING' | translate }}
          </button>
        }
      </div>

      <div class="space-y-2 pt-2 border-t" style="border-color: var(--border-color);">
        <p class="text-[10px] uppercase font-semibold tracking-wider" style="color: var(--text-muted);">
          {{ 'EVENTS.FACE_ASSIGN_NEW_TITLE' | translate }}
        </p>
        <form [formGroup]="createForm" class="flex flex-col gap-1">
          <mat-form-field ivapField="form" subscriptSizing="dynamic" appearance="outline">
            <mat-label>{{ 'EVENTS.FACE_ASSIGN_EMAIL' | translate }}</mat-label>
            <input matInput type="email" formControlName="email" autocomplete="off" />
          </mat-form-field>
          <mat-form-field ivapField="form" subscriptSizing="dynamic" appearance="outline">
            <mat-label>{{ 'EVENTS.FACE_ASSIGN_PASSWORD' | translate }}</mat-label>
            <input matInput type="password" formControlName="password" autocomplete="new-password" />
          </mat-form-field>
          <mat-form-field ivapField="form" subscriptSizing="dynamic" appearance="outline">
            <mat-label>{{ 'EVENTS.FACE_ASSIGN_FULL_NAME' | translate }}</mat-label>
            <input matInput formControlName="full_name" />
          </mat-form-field>
          <mat-form-field ivapField="form" subscriptSizing="dynamic" appearance="outline">
            <mat-label>{{ 'EVENTS.FACE_ASSIGN_ROLE' | translate }}</mat-label>
            <mat-select formControlName="role">
              <mat-option value="company_admin">Company Admin</mat-option>
              <mat-option value="user">User</mat-option>
            </mat-select>
          </mat-form-field>
          <button
            mat-flat-button
            type="button"
            class="w-full !rounded-xl"
            style="background: linear-gradient(135deg, var(--accent-green), var(--accent-cyan)) !important; color: white !important;"
            [disabled]="createForm.invalid || savingNew()"
            (click)="createUserAndEnroll()"
          >
            @if (savingNew()) {
              <mat-spinner diameter="20" class="inline-block align-middle mr-2" />
            }
            {{ 'EVENTS.FACE_ASSIGN_CREATE_ENROLL' | translate }}
          </button>
        </form>
      </div>
    </mat-dialog-content>
    <mat-dialog-actions align="end">
      <button mat-button mat-dialog-close style="color: var(--text-muted);">
        {{ 'EVENTS.DETAIL_CLOSE' | translate }}
      </button>
    </mat-dialog-actions>
  `,
})
export class EventFaceAssignDialogComponent implements OnInit {
  private http = inject(HttpClient);
  private userService = inject(UserService);
  private tokenService = inject(TokenService);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);
  private fb = inject(FormBuilder);
  private dialogRef = inject(MatDialogRef<EventFaceAssignDialogComponent>);
  private dialogData = inject<EventFaceAssignDialogData>(MAT_DIALOG_DATA);

  readonly event = this.dialogData.event;
  readonly unknownFaceCount = unknownFaceDetectionCount(this.event.payload);

  users = signal<UserResponse[]>([]);
  usersLoading = signal(false);
  savingExisting = signal(false);
  savingNew = signal(false);

  get snapshotDisplayUrl(): string | null {
    return resolveApiMediaUrl(this.event.snapshot_url);
  }

  existingUserControl = this.fb.control<string | null>(null, Validators.required);
  createForm = this.fb.nonNullable.group({
    email: ['', [Validators.required, Validators.email]],
    password: ['', [Validators.required, Validators.minLength(8)]],
    full_name: ['', Validators.required],
    role: this.fb.nonNullable.control<'company_admin' | 'user'>('user', Validators.required),
  });

  ngOnInit(): void {
    const companyId =
      this.tokenService.getRole() === 'superadmin'
        ? this.event.company_id
        : (this.tokenService.getCompanyId() ?? this.event.company_id);
    this.usersLoading.set(true);
    this.userService.list({ company_id: companyId || undefined, limit: 200 }).subscribe({
      next: (r) => {
        this.users.set(r.items);
        this.usersLoading.set(false);
      },
      error: (err) => {
        this.usersLoading.set(false);
        this.toastr.error(
          err.error?.detail ?? this.translate.instant('EVENTS.FACE_ASSIGN_USERS_LOAD_ERROR'),
          this.translate.instant('EVENTS.FACE_ASSIGN_ENROLL_ERROR'),
        );
      },
    });
  }

  enrollExistingUser(): void {
    const userId = this.existingUserControl.value;
    if (!userId) return;
    this.savingExisting.set(true);
    this.fetchSnapshotBlob()
      .pipe(
        switchMap((blob) => this.userService.enrollFaceBlob(userId, blob, 'event-snapshot.jpg')),
        catchError((err: { error?: { detail?: string }; message?: string }) => {
          const msg =
            err?.error?.detail ??
            err?.message ??
            this.translate.instant('EVENTS.FACE_ASSIGN_SNAPSHOT_ERROR');
          this.toastr.error(msg, this.translate.instant('EVENTS.FACE_ASSIGN_ENROLL_ERROR'));
          this.savingExisting.set(false);
          return EMPTY;
        }),
      )
      .subscribe({
        next: (resp) => {
          this.savingExisting.set(false);
          this.handleEnrollResponse(resp);
          this.dialogRef.close(true);
        },
      });
  }

  createUserAndEnroll(): void {
    if (this.createForm.invalid) return;
    this.savingNew.set(true);
    const raw = this.createForm.getRawValue();
    const companyId =
      this.tokenService.getRole() === 'superadmin'
        ? this.event.company_id
        : (this.tokenService.getCompanyId() ?? this.event.company_id);
    this.userService
      .create({
        email: raw.email,
        password: raw.password,
        full_name: raw.full_name,
        role: raw.role,
        company_id: companyId || undefined,
      })
      .pipe(
        switchMap((user) =>
          this.fetchSnapshotBlob().pipe(
            switchMap((blob) => this.userService.enrollFaceBlob(user.id, blob, 'event-snapshot.jpg')),
          ),
        ),
        catchError((err: { error?: { detail?: string }; message?: string }) => {
          this.savingNew.set(false);
          const detail = err?.error?.detail ?? err?.message;
          this.toastr.error(
            detail ?? this.translate.instant('EVENTS.FACE_ASSIGN_ENROLL_ERROR'),
            this.translate.instant('EVENTS.FACE_ASSIGN_ENROLL_ERROR'),
          );
          return EMPTY;
        }),
      )
      .subscribe({
        next: (resp) => {
          this.savingNew.set(false);
          if (resp.status === 202) {
            this.toastr.info(
              this.translate.instant('EVENTS.FACE_ASSIGN_USER_CREATED') +
                ' ' +
                (resp.body?.message ?? this.translate.instant('EVENTS.FACE_ASSIGN_ENROLL_QUEUED')),
              this.translate.instant('EVENTS.FACE_ASSIGN_PROCESSING'),
            );
          } else {
            this.toastr.success(this.translate.instant('EVENTS.FACE_ASSIGN_USER_CREATED'), '');
          }
          this.dialogRef.close(true);
        },
      });
  }

  private handleEnrollResponse(resp: HttpResponse<FaceEnrollApiResponse>): void {
    if (resp.status === 202) {
      this.toastr.info(
        resp.body?.message ?? this.translate.instant('EVENTS.FACE_ASSIGN_ENROLL_QUEUED'),
        this.translate.instant('EVENTS.FACE_ASSIGN_PROCESSING'),
      );
    } else {
      this.toastr.success(this.translate.instant('EVENTS.FACE_ASSIGN_ENROLL_SUCCESS'), '');
    }
  }

  private fetchSnapshotBlob() {
    const url = this.snapshotDisplayUrl;
    if (!url) {
      return throwError(() => new Error(this.translate.instant('EVENTS.FACE_ASSIGN_NO_SNAPSHOT')));
    }
    return this.http.get(url, { responseType: 'blob' }).pipe(
      switchMap((blob) => {
        if (blob.type.includes('application/json')) {
          return from(blob.text()).pipe(
            switchMap((text) => {
              let detail = text;
              try {
                const j = JSON.parse(text) as { detail?: string };
                if (j?.detail) detail = j.detail;
              } catch {
                /* keep text */
              }
              return throwError(() => new Error(detail));
            }),
          );
        }
        return of(blob);
      }),
    );
  }
}
