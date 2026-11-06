import { FormBuilder, FormGroup } from '@angular/forms';
import {
  advancedRoiRectCrossValidator,
  createPipelineDialogForm,
  hasAnyRoi,
  loadInitialPolygon,
  normalizePipelineDialogData,
  parseEventLabelsText,
  parseRoiScalar,
} from './pipeline-dialog-form.util';

describe('pipeline-dialog-form.util', () => {
  const fb = new FormBuilder();

  describe('normalizePipelineDialogData', () => {
    it('unwraps wrapped dialog payload', () => {
      const result = normalizePipelineDialogData({
        pipeline: null,
        focusRoi: true,
        defaultCameraId: ' cam-1 ',
        prefillAlgorithmCode: ' ppe ',
      });
      expect(result.focusRoiAfterOpen).toBe(true);
      expect(result.defaultCameraIdForCreate).toBe('cam-1');
      expect(result.prefillAlgorithmCode).toBe('ppe');
    });

    it('passes through a pipeline row', () => {
      const row = { id: 'p1' } as never;
      expect(normalizePipelineDialogData(row).data).toBe(row);
    });
  });

  describe('parseRoiScalar', () => {
    it('returns NaN for empty values', () => {
      expect(Number.isNaN(parseRoiScalar({ value: '' } as never))).toBe(true);
    });

    it('parses comma decimals', () => {
      expect(parseRoiScalar({ value: '0,25' } as never)).toBe(0.25);
    });
  });

  describe('advancedRoiRectCrossValidator', () => {
    it('passes when ROI is disabled', () => {
      const group = fb.group({
        roi_enabled: [false],
        roi_kind: ['rect'],
        roi_x: [0],
        roi_y: [0],
        roi_w: [0],
        roi_h: [0],
      });
      expect(advancedRoiRectCrossValidator(group)).toBeNull();
    });

    it('rejects rect overflow past normalized bounds', () => {
      const group = fb.group({
        roi_enabled: [true],
        roi_kind: ['rect'],
        roi_x: [0.9],
        roi_y: [0],
        roi_w: [0.2],
        roi_h: [0.2],
      });
      expect(advancedRoiRectCrossValidator(group)).toEqual({ roiRectOverflow: true });
    });
  });

  describe('loadInitialPolygon / hasAnyRoi', () => {
    it('loads polygon vertices from ai_config', () => {
      const poly = loadInitialPolygon({
        roi_polygon: [
          { x: 0, y: 0 },
          { x: 1, y: 0 },
          { x: 0.5, y: 1 },
        ],
      });
      expect(poly).toHaveLength(3);
      expect(hasAnyRoi({ roi_polygon: poly })).toBe(true);
    });
  });

  describe('parseEventLabelsText', () => {
    it('splits on commas and newlines', () => {
      expect(parseEventLabelsText('helmet, vest\nboots')).toEqual(['helmet', 'vest', 'boots']);
    });
  });

  describe('createPipelineDialogForm', () => {
    it('builds nested stream/detection/advanced groups', () => {
      const form = createPipelineDialogForm(fb, null, {
        confidence_threshold: 0.7,
        roi_rect: { x: 0.1, y: 0.2, w: 0.3, h: 0.4 },
      });
      expect(form.get('stream')).toBeTruthy();
      expect(form.get('detection.cascadeRows')).toBeTruthy();
      const advanced = form.get('advanced') as FormGroup;
      expect(advanced.get('confidence_threshold')).toBeNull();
      expect(advanced.get('roi_enabled')?.value).toBe(true);
      expect(advanced.get('roi_x')?.value).toBe(0.1);
    });
  });
});
