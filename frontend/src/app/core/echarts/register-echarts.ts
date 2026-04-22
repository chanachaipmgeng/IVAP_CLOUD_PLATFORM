/**
 * ECharts แบบ modular (tree-shake) + chunk เดียวสำหรับ dynamic import จาก ngx-echarts
 * ใช้ Bar / Line / Pie / Radar ตาม dashboard + analytics
 */
import * as echarts from 'echarts/core';
import { BarChart, LineChart, PieChart, RadarChart } from 'echarts/charts';
import {
  DatasetComponent,
  GridComponent,
  RadarComponent,
  TitleComponent,
  TooltipComponent,
  TransformComponent,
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
  BarChart,
  LineChart,
  PieChart,
  RadarChart,
  LabelLayout,
  UniversalTransition,
  CanvasRenderer,
]);

export { echarts };
