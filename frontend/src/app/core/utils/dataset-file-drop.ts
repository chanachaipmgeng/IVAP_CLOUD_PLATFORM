import { DATASET_YOLO_ZIP_MAX_BYTES } from '../constants/ai-studio-upload';

const IMAGE_EXTENSIONS = new Set([
  'jpg',
  'jpeg',
  'png',
  'gif',
  'webp',
  'bmp',
  'tif',
  'tiff',
]);

export type DatasetDropPayload =
  | { kind: 'zip'; file: File }
  | { kind: 'images'; files: File[] };

export function isDatasetImageFile(file: File): boolean {
  if (file.type.startsWith('image/')) return true;
  const ext = file.name.split('.').pop()?.toLowerCase() ?? '';
  return IMAGE_EXTENSIONS.has(ext);
}

export function isDatasetZipFile(file: File): boolean {
  return file.name.toLowerCase().endsWith('.zip');
}

/** Classify dropped files for dataset upload (single .zip or one/more images). */
export function classifyDatasetDropFiles(
  fileList: FileList | File[],
): DatasetDropPayload | null {
  const files = Array.from(fileList);
  if (files.length === 0) return null;

  const zips = files.filter(isDatasetZipFile);
  const images = files.filter(isImageFile);

  if (zips.length === 1 && files.length === 1) {
    return { kind: 'zip', file: zips[0] };
  }
  if (zips.length > 0 && images.length > 0) return null;
  if (zips.length > 1) return null;
  if (images.length > 0) return { kind: 'images', files: images };
  return null;
}

function isImageFile(file: File): boolean {
  return isDatasetImageFile(file);
}

export { allowFileDrop as allowDatasetFileDrop } from './file-drop';
export { isDragLeaveHost } from './file-drop';

export function validateZipSize(file: File): boolean {
  return file.size <= DATASET_YOLO_ZIP_MAX_BYTES;
}
