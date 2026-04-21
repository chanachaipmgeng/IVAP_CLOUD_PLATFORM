import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';
import {
  DatasetCreate, DatasetResponse, DatasetDetailResponse,
  TrainingJobCreate, TrainingJobResponse, PlaygroundResult,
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
  ): Observable<PlaygroundResult> {
    const formData = new FormData();
    formData.append('file', file);
    formData.append('algorithm_code', algorithmCode);
    formData.append('confidence', confidence.toString());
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
}
