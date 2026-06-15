import { Observable, throwError } from 'rxjs';
import { AIStudioService } from '../../../core/services/ai-studio.service';
import {
  classifyDatasetDropFiles,
  validateZipSize,
} from '../../../core/utils/dataset-file-drop';
import { DATASET_YOLO_ZIP_MAX_LABEL } from '../../../core/constants/ai-studio-upload';

export type DatasetDropUploadResult =
  | { kind: 'zip'; extracted_files: number; image_count: number }
  | { kind: 'images'; uploaded: number };

export class DatasetDropUploadError extends Error {
  constructor(
    message: string,
    readonly code: 'invalid' | 'zip_too_large',
  ) {
    super(message);
  }
}

export function uploadFilesToDataset(
  studio: AIStudioService,
  datasetId: string,
  fileList: FileList | File[],
): Observable<DatasetDropUploadResult> {
  const payload = classifyDatasetDropFiles(fileList);
  if (!payload) {
    return throwError(() => new DatasetDropUploadError('invalid', 'invalid'));
  }
  if (payload.kind === 'zip') {
    if (!validateZipSize(payload.file)) {
      return throwError(
        () => new DatasetDropUploadError(DATASET_YOLO_ZIP_MAX_LABEL, 'zip_too_large'),
      );
    }
    return new Observable((subscriber) => {
      studio.uploadYoloZip(datasetId, payload.file).subscribe({
        next: (res) => {
          subscriber.next({
            kind: 'zip',
            extracted_files: res.extracted_files,
            image_count: res.image_count,
          });
          subscriber.complete();
        },
        error: (err) => subscriber.error(err),
      });
    });
  }
  return new Observable((subscriber) => {
    studio.uploadImages(datasetId, payload.files).subscribe({
      next: (res) => {
        subscriber.next({ kind: 'images', uploaded: res.uploaded });
        subscriber.complete();
      },
      error: (err) => subscriber.error(err),
    });
  });
}
