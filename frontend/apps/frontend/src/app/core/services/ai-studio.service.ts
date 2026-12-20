import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpContext, HttpParams } from '@angular/common/http';
import { BYPASS_CACHE } from '../interceptors/cache.interceptor';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';
import {
  AnnotationResponse, AnnotationUpdateRequest, AutoLabelJobResponse,
  DatasetCreate, DatasetResponse, DatasetDetailResponse, DatasetStatsResponse,
  DatasetClassesResponse,
  DatasetVersionResponse,
  SaveToDatasetRequest, SaveToDatasetResponse,
  TrainingJobCreate, TrainingJobResponse, TrainingRunArtifactsResponse, PlaygroundResult,
  PlaygroundStatus,   PlaygroundHistoryResponse, PlaygroundModelPreview, ModelCompareResponse,
} from '../models';

@Injectable({ providedIn: 'root' })
export class AIStudioService {
  private http = inject(HttpClient);
  private baseUrl = `${environment.apiUrl}/ai-studio`;

  // Playground
  playgroundImage(
    file: File,
    algorithmCode = 'yolov8',
    confidence = 0.5,
    modelPath?: string | null,
    sourceKind: 'image' | 'webcam' | 'camera' = 'image',
  ): Observable<PlaygroundResult> {
    const formData = new FormData();
    formData.append('file', file);
    formData.append('algorithm_code', algorithmCode);
    formData.append('confidence', confidence.toString());
    formData.append('source_kind', sourceKind);
    if (modelPath) {
      formData.append('model_path', modelPath);
    }
    return this.http.post<PlaygroundResult>(`${this.baseUrl}/playground/image`, formData);
  }

  /** First decoded frame from a short video (mp4/webm/mov). */
  playgroundVideo(
    file: File,
    algorithmCode = 'yolov8',
    confidence = 0.5,
    modelPath?: string | null,
  ): Observable<PlaygroundResult> {
    const formData = new FormData();
    formData.append('file', file);
    formData.append('algorithm_code', algorithmCode);
    formData.append('confidence', confidence.toString());
    if (modelPath) {
      formData.append('model_path', modelPath);
    }
    return this.http.post<PlaygroundResult>(`${this.baseUrl}/playground/video`, formData);
  }

  getPlaygroundStatus(): Observable<PlaygroundStatus> {
    return this.http.get<PlaygroundStatus>(`${this.baseUrl}/playground/status`);
  }

  getPlaygroundHistory(limit = 15): Observable<PlaygroundHistoryResponse> {
    const params = new HttpParams().set('limit', String(limit));
    return this.http.get<PlaygroundHistoryResponse>(`${this.baseUrl}/playground/history`, {
      params,
    });
  }

  getPlaygroundModelPreview(
    algorithmCode: string,
    modelPath?: string | null,
  ): Observable<PlaygroundModelPreview> {
    let params = new HttpParams().set('algorithm_code', algorithmCode);
    if (modelPath) {
      params = params.set('model_path', modelPath);
    }
    return this.http.get<PlaygroundModelPreview>(`${this.baseUrl}/playground/model-preview`, {
      params,
    });
  }

  compareModels(
    leftId: string,
    rightId: string,
    companyId?: string,
  ): Observable<ModelCompareResponse> {
    let params = new HttpParams().set('left_id', leftId).set('right_id', rightId);
    if (companyId) params = params.set('company_id', companyId);
    return this.http.get<ModelCompareResponse>(`${this.baseUrl}/models/compare`, {
      params,
      context: new HttpContext().set(BYPASS_CACHE, true),
    });
  }

  // Datasets
  createDataset(data: DatasetCreate): Observable<DatasetResponse> {
    return this.http.post<DatasetResponse>(`${this.baseUrl}/datasets`, data);
  }

  listDatasets(): Observable<DatasetResponse[]> {
    return this.http.get<DatasetResponse[]>(`${this.baseUrl}/datasets`);
  }

  getDataset(id: string): Observable<DatasetDetailResponse> {
    return this.http.get<DatasetDetailResponse>(`${this.baseUrl}/datasets/${id}`);
  }

  getDatasetImageFile(imageId: string): Observable<Blob> {
    return this.http.get(`${this.baseUrl}/dataset-images/${imageId}/file`, {
      responseType: 'blob',
    });
  }

  listDatasetVersions(datasetId: string): Observable<DatasetVersionResponse[]> {
    return this.http.get<DatasetVersionResponse[]>(
      `${this.baseUrl}/datasets/${datasetId}/versions`,
    );
  }

  createDatasetVersion(datasetId: string): Observable<DatasetVersionResponse> {
    return this.http.post<DatasetVersionResponse>(
      `${this.baseUrl}/datasets/${datasetId}/versions`,
      { source: 'manual' },
    );
  }

  restoreDatasetVersion(
    datasetId: string,
    versionId: string,
  ): Observable<DatasetVersionResponse> {
    return this.http.post<DatasetVersionResponse>(
      `${this.baseUrl}/datasets/${datasetId}/versions/${versionId}/restore`,
      {},
    );
  }

  getDatasetClasses(datasetId: string): Observable<DatasetClassesResponse> {
    return this.http.get<DatasetClassesResponse>(
      `${this.baseUrl}/datasets/${datasetId}/classes`,
    );
  }

  updateDatasetClasses(
    datasetId: string,
    names: string[],
  ): Observable<DatasetClassesResponse> {
    return this.http.put<DatasetClassesResponse>(
      `${this.baseUrl}/datasets/${datasetId}/classes`,
      { names },
    );
  }

  uploadImages(datasetId: string, files: File[]): Observable<{ uploaded: number }> {
    const formData = new FormData();
    files.forEach(f => formData.append('files', f));
    return this.http.post<{ uploaded: number }>(`${this.baseUrl}/datasets/${datasetId}/images`, formData);
  }

  uploadYoloZip(
    datasetId: string,
    file: File,
  ): Observable<{ extracted_files: number; image_count: number }> {
    const formData = new FormData();
    formData.append('file', file);
    return this.http.post<{ extracted_files: number; image_count: number }>(
      `${this.baseUrl}/datasets/${datasetId}/yolo-zip`,
      formData,
    );
  }

  deleteDataset(id: string): Observable<void> {
    return this.http.delete<void>(`${this.baseUrl}/datasets/${id}`);
  }

  // Training
  createTrainingJob(data: TrainingJobCreate): Observable<TrainingJobResponse> {
    return this.http.post<TrainingJobResponse>(`${this.baseUrl}/train`, data);
  }

  listTrainingJobs(): Observable<TrainingJobResponse[]> {
    return this.http.get<TrainingJobResponse[]>(`${this.baseUrl}/train`);
  }

  getTrainingJob(id: string): Observable<TrainingJobResponse> {
    return this.http.get<TrainingJobResponse>(`${this.baseUrl}/train/${id}`);
  }

  cancelTrainingJob(id: string): Observable<TrainingJobResponse> {
    return this.http.post<TrainingJobResponse>(`${this.baseUrl}/train/${id}/cancel`, {});
  }

  /** Resume failed training from Ultralytics ``last.pt`` (same job id). */
  resumeTrainingJob(id: string): Observable<TrainingJobResponse> {
    return this.http.post<TrainingJobResponse>(`${this.baseUrl}/train/${id}/resume`, {});
  }

  deleteTrainingJob(
    id: string,
    options?: { deleteArtifacts?: boolean; deleteWeights?: boolean },
  ): Observable<void> {
    let params = new HttpParams();
    if (options?.deleteArtifacts !== undefined) {
      params = params.set('delete_artifacts', String(options.deleteArtifacts));
    }
    if (options?.deleteWeights !== undefined) {
      params = params.set('delete_weights', String(options.deleteWeights));
    }
    return this.http.delete<void>(`${this.baseUrl}/train/${id}`, { params });
  }

  getTrainingRunArtifacts(jobId: string): Observable<TrainingRunArtifactsResponse> {
    return this.http.get<TrainingRunArtifactsResponse>(
      `${this.baseUrl}/train/${jobId}/run-artifacts`,
    );
  }

  /** Authenticated download (JWT via interceptor) — use with blob URLs for ``<img>``. */
  fetchTrainingArtifactBlob(jobId: string, filename: string) {
    return this.http.get(`${this.baseUrl}/train/${jobId}/artifacts/${encodeURIComponent(filename)}`, {
      responseType: 'blob',
    });
  }

  trainingArtifactDownloadUrl(jobId: string, filename: string): string {
    return `${this.baseUrl}/train/${jobId}/artifacts/${encodeURIComponent(filename)}`;
  }

  // ── Phase 2.1: Annotation editor ───────────────────────────────────────
  updateAnnotations(
    imageId: string,
    body: AnnotationUpdateRequest,
  ): Observable<AnnotationResponse> {
    return this.http.patch<AnnotationResponse>(
      `${this.baseUrl}/dataset-images/${imageId}/annotations`,
      body,
    );
  }

  // ── Phase 2.7: Dataset health ──────────────────────────────────────────
  getDatasetStats(datasetId: string): Observable<DatasetStatsResponse> {
    return this.http.get<DatasetStatsResponse>(
      `${this.baseUrl}/datasets/${datasetId}/stats`,
    );
  }

  // ── Phase 3.8: Auto-label ──────────────────────────────────────────────
  queueAutoLabel(
    datasetId: string,
    aiModelId: string,
    confidenceThreshold = 0.35,
  ): Observable<AutoLabelJobResponse> {
    return this.http.post<AutoLabelJobResponse>(
      `${this.baseUrl}/datasets/${datasetId}/auto-label`,
      { ai_model_id: aiModelId, confidence_threshold: confidenceThreshold },
    );
  }

  // ── Phase 2.2: Training Detail ─────────────────────────────────────────
  getTrainingProgress(id: string): Observable<{
    job_id: string;
    progress?: number | null;
    status?: string | null;
    epoch?: number;
    total_epochs?: number;
  }> {
    return this.http.get<{
      job_id: string;
      progress?: number | null;
      status?: string | null;
      epoch?: number;
      total_epochs?: number;
    }>(`${this.baseUrl}/train/${id}/progress`);
  }

  promoteTrainingJob(
    id: string,
    body: {
      name: string;
      algorithm_code: string;
      model_type?: string;
      version?: string | null;
      set_active?: boolean;
    },
  ): Observable<unknown> {
    return this.http.post(`${this.baseUrl}/train/${id}/promote`, body);
  }

  // ── Phase 2.6: Save-to-dataset shortcuts ───────────────────────────────
  saveImageToDataset(
    datasetId: string,
    body: SaveToDatasetRequest,
  ): Observable<SaveToDatasetResponse> {
    return this.http.post<SaveToDatasetResponse>(
      `${this.baseUrl}/datasets/${datasetId}/save-image`,
      body,
    );
  }
}
