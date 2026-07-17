import { AlgorithmDefinition, AIModelListItem } from '../models';

const FACE_TYPES = new Set(['insightface', 'face_recognition', 'face']);

/** Compatible ``model_type`` when ``algorithm_code`` is not set yet. */
const TYPE_GROUPS: Record<string, Set<string>> = {
  yolov8: new Set(['yolov8', 'yolo', 'yolov5', 'yolov8_pose', 'yolov8_seg', 'object_detection', 'custom']),
  yolov8_pose: new Set(['yolov8_pose', 'yolov8', 'yolo', 'object_detection']),
  object_detection: new Set(['yolov8', 'yolo', 'object_detection', 'custom']),
  insightface: new Set(['insightface', 'face_recognition', 'face']),
  face_recognition: new Set(['insightface', 'face_recognition', 'face']),
  face: new Set(['insightface', 'face_recognition', 'face']),
  custom_logic: new Set(['custom_logic', 'custom']),
  custom: new Set(['custom', 'yolov8', 'object_detection']),
};

function normType(t: string | null | undefined): string {
  return (t ?? '').trim().toLowerCase();
}

function typesCompatible(algoType: string, modelType: string): boolean {
  const a = normType(algoType);
  const m = normType(modelType);
  if (!a || !m) return false;
  if (a === m) return true;
  const group = TYPE_GROUPS[a];
  return group ? group.has(m) : false;
}

export function algorithmTypeMatchesModelType(algoModelType: string, modelType: string): boolean {
  return typesCompatible(algoModelType, modelType);
}

export function algorithmMatchesModel(
  algo: Pick<AlgorithmDefinition, 'code' | 'model_type'>,
  model: Pick<AIModelListItem, 'model_type' | 'algorithm_code' | 'runtime_ready'>,
): boolean {
  if (model.runtime_ready !== true) {
    return false;
  }
  const code = (model.algorithm_code ?? '').trim();
  if (code && code === algo.code) {
    return true;
  }
  return typesCompatible(algo.model_type, model.model_type);
}

export function countReadyModelsForAlgorithm(
  algo: Pick<AlgorithmDefinition, 'code' | 'model_type'>,
  models: AIModelListItem[],
): number {
  return models.filter((m) => algorithmMatchesModel(algo, m)).length;
}

export function isPromotableAlgorithmType(modelType: string | null | undefined): boolean {
  const t = normType(modelType);
  if (FACE_TYPES.has(t)) {
    return false;
  }
  return true;
}
