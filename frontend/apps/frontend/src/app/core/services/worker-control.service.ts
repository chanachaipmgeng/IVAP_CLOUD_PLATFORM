import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';

/** Payload จาก ``GET /worker/stats`` — ยืดหยุ่นตาม worker heartbeat JSON */
export type WorkerHeartbeatPayload = Record<string, unknown> & {
  worker_id?: string;
  active_pipelines?: number;
  active_previews?: number;
  active_face_enroll_jobs?: number;
  active_playground_jobs?: number;
  timestamp?: number;
  rss_mb?: number;
  cpu_percent?: number;
};

export interface WorkerStatsResponse {
  workers: WorkerHeartbeatPayload[];
}

export interface ReloadModelsResponse {
  published: number;
  channel: string;
}

export interface WorkerReloadResultRow {
  worker_id?: string;
  result?: string;
  timestamp?: number;
  _redis_key?: string;
}

export interface WorkerReloadResultsResponse {
  results: WorkerReloadResultRow[];
}

@Injectable({ providedIn: 'root' })
export class WorkerControlService {
  private http = inject(HttpClient);
  private base = `${environment.apiUrl}/worker`;

  getStats(): Observable<WorkerStatsResponse> {
    return this.http.get<WorkerStatsResponse>(`${this.base}/stats`);
  }

  postReloadModels(): Observable<ReloadModelsResponse> {
    return this.http.post<ReloadModelsResponse>(`${this.base}/reload-models`, {});
  }

  getReloadResults(): Observable<WorkerReloadResultsResponse> {
    return this.http.get<WorkerReloadResultsResponse>(`${this.base}/reload-results`);
  }
}
