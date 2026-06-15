import { Injectable, inject, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable, tap } from 'rxjs';
import { environment } from '../../../environments/environment';
import { CompanyProfileResponse, CompanyProfileUpdate } from '../models';

@Injectable({ providedIn: 'root' })
export class TenantCompanyProfileService {
  private http = inject(HttpClient);
  private baseUrl = `${environment.apiUrl}/settings/company`;

  readonly profile = signal<CompanyProfileResponse | null>(null);
  readonly loading = signal(false);

  load(): Observable<CompanyProfileResponse> {
    this.loading.set(true);
    return this.http.get<CompanyProfileResponse>(this.baseUrl).pipe(
      tap({
        next: (data) => {
          this.profile.set(data);
          this.loading.set(false);
        },
        error: () => this.loading.set(false),
      }),
    );
  }

  update(data: CompanyProfileUpdate): Observable<CompanyProfileResponse> {
    return this.http.put<CompanyProfileResponse>(this.baseUrl, data).pipe(
      tap((res) => this.profile.set(res)),
    );
  }

  uploadLogo(file: File): Observable<CompanyProfileResponse> {
    const form = new FormData();
    form.append('file', file, file.name);
    return this.http.post<CompanyProfileResponse>(`${this.baseUrl}/logo`, form).pipe(
      tap((res) => this.profile.set(res)),
    );
  }

  deleteLogo(): Observable<CompanyProfileResponse> {
    return this.http.delete<CompanyProfileResponse>(`${this.baseUrl}/logo`).pipe(
      tap((res) => this.profile.set(res)),
    );
  }

  clear(): void {
    this.profile.set(null);
  }
}
