import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';

@Injectable({ providedIn: 'root' })
export class UserPreferencesService {
  private http = inject(HttpClient);
  private url = `${environment.apiUrl}/users/me/preferences`;

  get(): Observable<Record<string, unknown>> {
    return this.http.get<Record<string, unknown>>(this.url);
  }

  patch(prefs: Record<string, unknown>): Observable<Record<string, unknown>> {
    return this.http.put<Record<string, unknown>>(this.url, prefs);
  }
}
