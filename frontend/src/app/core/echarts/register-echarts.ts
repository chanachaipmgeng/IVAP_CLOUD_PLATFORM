/**
 * ECharts แบบ modular (tree-shake) + chunk เดียวสำหรับ dynamic import จาก ngx-echarts
 * ใช้ Bar / Line / Pie / Radar / Heatmap ตาม dashboard + analytics
 */
import * as echarts from 'echarts/core';
import { BarChart, HeatmapChart, LineChart, PieChart, RadarChart } from 'echarts/charts';
import {
  DatasetComponent,
  GridComponent,
  RadarComponent,
  TitleComponent,
  TooltipComponent,
  TransformComponent,
  VisualMapComponent,
} from 'echarts/components';
import { LabelLayout, UniversalTransition } from 'echarts/features';
import { CanvasRenderer } from 'echarts/renderers';

echarts.use([
  GridComponent,
  TooltipComponent,
  TitleComponent,
  DatasetComponent,
  TransformComponent,
  RadarComponent,
  VisualMapComponent,
  BarChart,
  LineChart,
  PieChart,
  RadarChart,
  HeatmapChart,
  LabelLayout,
  UniversalTransition,
  CanvasRenderer,
]);

export { echarts };
