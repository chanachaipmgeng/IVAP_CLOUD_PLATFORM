import { Routes } from '@angular/router';
import { DocsViewerComponent } from './docs-viewer.component';
import { DocsLayoutComponent } from './docs-layout.component';

export const DOCS_ROUTES: Routes = [
  {
    path: '',
    component: DocsLayoutComponent,
    children: [
      { path: '', redirectTo: 'product-overview', pathMatch: 'full' },
      // Overview & Plan
      {
        path: 'product-overview',
        component: DocsViewerComponent,
        data: { docPath: '/docs/product-hub/ivap-product-overview.html' },
      },
      {
        path: 'plan-kanban',
        component: DocsViewerComponent,
        data: { docPath: '/docs/plan-hub/ivap-plan-kanban.html' },
      },
      // Architecture
      {
        path: 'architecture',
        component: DocsViewerComponent,
        data: { docPath: '/docs/สถาปัตยกรรมระบบ.md' },
      },
      {
        path: 'database-models',
        component: DocsViewerComponent,
        data: { docPath: '/docs/ฐานข้อมูลและโมเดลข้อมูล.md' },
      },
      {
        path: 'data-integration',
        component: DocsViewerComponent,
        data: { docPath: '/docs/data-integration-blueprint.md' },
      },
      // Frontend & UI
      {
        path: 'frontend-ui-chrome',
        component: DocsViewerComponent,
        data: { docPath: '/docs/frontend-ui-chrome.md' },
      },
      {
        path: 'frontend-structure',
        component: DocsViewerComponent,
        data: { docPath: '/docs/อ้างอิง-หน้า-Frontend-และโครงสร้าง.md' },
      },
      {
        path: 'pipeline-ux',
        component: DocsViewerComponent,
        data: { docPath: '/docs/ไปป์ไลน์-UX-และ-ROI.md' },
      },
      // Backend & API
      {
        path: 'api-websocket',
        component: DocsViewerComponent,
        data: { docPath: '/docs/อ้างอิง-API-และ-WebSocket.md' },
      },
      {
        path: 'api-versioning',
        component: DocsViewerComponent,
        data: { docPath: '/docs/api-versioning.md' },
      },
      {
        path: 'env-redis-worker',
        component: DocsViewerComponent,
        data: { docPath: '/docs/ตัวแปรสภาพแวดล้อม-Redis-และ-Worker.md' },
      },
      // AI & Models
      {
        path: 'training-guidelines',
        component: DocsViewerComponent,
        data: { docPath: '/docs/แนวทางเทรนโมเดล-SaaS-PPE.md' },
      },
      {
        path: 'face-recognition',
        component: DocsViewerComponent,
        data: { docPath: '/docs/คู่มือ-Face-Recognition.md' },
      },
      // Operations & Admin
      {
        path: 'admin-manual',
        component: DocsViewerComponent,
        data: { docPath: '/docs/คู่มือผู้ดูแลระบบ.md' },
      },
      {
        path: 'security-operations',
        component: DocsViewerComponent,
        data: { docPath: '/docs/ความปลอดภัยและการปฏิบัติการ.md' },
      },
      {
        path: 'troubleshooting',
        component: DocsViewerComponent,
        data: { docPath: '/docs/การแก้ปัญหาเบื้องต้น.md' },
      }
    ]
  }
];
