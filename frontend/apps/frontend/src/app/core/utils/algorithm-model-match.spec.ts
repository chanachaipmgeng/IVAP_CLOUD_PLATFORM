import {
  algorithmMatchesModel,
  algorithmTypeMatchesModelType,
  countReadyModelsForAlgorithm,
  isPromotableAlgorithmType,
} from './algorithm-model-match';

describe('algorithm-model-match', () => {
  it('matches types and algorithm codes', () => {
    expect(algorithmTypeMatchesModelType('yolov8', 'object_detection')).toBe(true);
    expect(algorithmTypeMatchesModelType('insightface', 'yolov8')).toBe(false);

    const algo = { code: 'ppe', model_type: 'yolov8' };
    expect(
      algorithmMatchesModel(algo, {
        model_type: 'yolov8',
        algorithm_code: 'ppe',
        runtime_ready: true,
      }),
    ).toBe(true);
    expect(
      algorithmMatchesModel(algo, {
        model_type: 'yolov8',
        algorithm_code: null,
        runtime_ready: false,
      }),
    ).toBe(false);
  });

  it('counts ready models and promotable types', () => {
    const algo = { code: 'ppe', model_type: 'yolov8' };
    const models = [
      { model_type: 'yolov8', algorithm_code: 'ppe', runtime_ready: true },
      { model_type: 'yolov8', algorithm_code: 'other', runtime_ready: true },
      { model_type: 'insightface', algorithm_code: null, runtime_ready: true },
    ] as never[];
    // code match + compatible yolov8 type (even with other algorithm_code)
    expect(countReadyModelsForAlgorithm(algo, models)).toBe(2);
    expect(isPromotableAlgorithmType('yolov8')).toBe(true);
    expect(isPromotableAlgorithmType('face')).toBe(false);
  });
});
