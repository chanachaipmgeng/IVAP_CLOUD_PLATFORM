# 🔍 วิเคราะห์ Tech Stack Coverage — IVAP Frontend (Angular 21)

> วิเคราะห์จากโค้ดจริงใน [frontend/src/app](file:///d:/Project/myProject/AI_VISION/frontend/src/app) เปรียบเทียบกับ Checklist ที่เสนอ

---

## สรุปภาพรวม

| หมวด | สถานะ | ครอบคลุม |
|------|--------|----------|
| 🏗️ Architecture Strategy | 🟡 ครอบคลุมบางส่วน | ~40% |
| ⚡ Tech Stack & Performance | 🟢 ครอบคลุมดี | ~80% |
| 📋 Setup Phase | 🟡 ครอบคลุมบางส่วน | ~50% |
| 📋 Scaling Phase | 🟡 ครอบคลุมบางส่วน | ~55% |
| 📋 DevOps Phase | 🟡 ครอบคลุมบางส่วน | ~45% |

---

## 🏗️ 1. Architecture Strategy — โครงสร้างหลัก

### ❌ Nx Monorepo — ยังไม่มี
- **สถานะปัจจุบัน**: ใช้ Angular CLI มาตรฐาน single-project ([angular.json](file:///d:/Project/myProject/AI_VISION/frontend/angular.json))
- ไม่พบ `nx.json`, `project.json`, หรือ `workspace.json`
- ไม่ได้ติดตั้ง `@nx/angular` ใน [package.json](file:///d:/Project/myProject/AI_VISION/frontend/package.json)

> [!IMPORTANT]
> สำหรับ **22 features** ปัจจุบัน Angular CLI ยังรับไหว แต่ถ้าจะขยายไป **2,000 หน้าจอ** Nx จะจำเป็นมาก เพื่อ Affected Builds และ Module Boundaries

### 🟡 Apps Layer (Shell) — มีแนวคิด แต่ไม่แยก Nx Project
- [app.ts](file:///d:/Project/myProject/AI_VISION/frontend/src/app/app.ts) ทำหน้าที่เป็น Shell — เก็บเฉพาะ `<router-outlet>` + services init
- [app.routes.ts](file:///d:/Project/myProject/AI_VISION/frontend/src/app/app.routes.ts) ทำ Routing hub ด้วย `loadComponent()` / `loadChildren()` ซึ่งถูกต้อง
- แต่ทุกอย่างอยู่ใน single project เดียว ไม่ได้แยกเป็น Nx apps/libs

### 🟡 Libs Layer (Domain-Driven) — แยก folder ถูก แต่ไม่มี Library boundaries
โครงสร้างปัจจุบัน:
```
src/app/
├── core/          → interceptors, guards, services, stores, models
├── features/      → 22 feature folders (dashboard, cameras, pipelines, ...)
├── shared/        → 43 reusable components + directives + styles
├── layouts/       → superadmin-layout, tenant-layout
```

| Layer ที่เสนอ | สถานะ | หลักฐาน |
|---------------|--------|---------|
| **Feature Libs** (Smart Components) | ✅ มี folder แยก | 22 folders ใน `features/` |
| **UI Libs** (Dumb Components) | ✅ มี 43 shared components | `shared/components/` — bbox-overlay, kpi-grid, filter-bar, etc. |
| **Data Access Libs** (API+State) | ✅ มี แต่รวมใน core | `core/services/` (37 services) + `core/stores/` (3 SignalStores) |
| **Utils Libs** | ✅ มี | `core/utils/`, `core/constants/`, `core/config/` |

> [!WARNING]
> การแบ่ง **folder** ถูกต้องตามแนว Domain-Driven แต่ยังไม่ใช่ **Nx Libraries** ที่มี module boundaries enforce ผ่าน ESLint  
> → feature A สามารถ import จาก feature B ได้โดยไม่มีการเตือน

---

## ⚡ 2. Tech Stack & Performance

### ✅ Zoneless — ใช้แล้ว
```typescript
// app.config.ts L35
provideZonelessChangeDetection()
```
- ไม่พบ `zone.js` ใน [package.json](file:///d:/Project/myProject/AI_VISION/frontend/package.json) → ✅ ปิดสมบูรณ์

### 🟡 Signals — ใช้ปนกับ Legacy Decorators
| Pattern | จำนวนไฟล์ | สถานะ |
|---------|-----------|--------|
| `signal()` | **50+** files | ✅ ใช้แพร่หลาย |
| `computed()` | **47+** files | ✅ ใช้แพร่หลาย |
| `input()` (signal-based) | **14** files | 🟡 ยังน้อย |
| `output()` (signal-based) | **0** files | ❌ ยังไม่มีเลย |
| `@Input()` (decorator) | **23** files | ⚠️ Legacy debt |
| `@Output()` (decorator) | **11** files | ⚠️ Legacy debt |

> [!WARNING]
> **ยังไม่ถึง "100% Signals"** — มี ~23 ไฟล์ยังใช้ `@Input()` decorator + 11 ไฟล์ใช้ `@Output()` decorator  
> ส่วนใหญ่อยู่ใน `shared/components/` (page-header, filter-bar, kpi-strip, data-table-toolbar ฯลฯ)  
> ยังไม่มีการใช้ `output()` signal function เลย

### ✅ Lazy Loading — ครอบคลุมดีมาก
| ระดับ | หลักฐาน |
|-------|---------|
| **Route-level** `loadComponent()` | ✅ ทุก route ใน [app.routes.ts](file:///d:/Project/myProject/AI_VISION/frontend/src/app/app.routes.ts) |
| **Multi-level** `loadChildren()` | ✅ 5 child route modules: `cameras`, `settings`, `live`, `ai-studio`, `superadmin-ops` |
| **Dynamic import** (echarts) | ✅ `import('./core/echarts/register-echarts')` ใน app.config.ts |

### 🟡 @defer (Deferrable Views) — ใช้บ้าง
- พบ `@defer` ใน **3 ไฟล์** เท่านั้น:
  - [playback.component.html](file:///d:/Project/myProject/AI_VISION/frontend/src/app/features/playback/playback.component.html)
  - [video-wall.component.html](file:///d:/Project/myProject/AI_VISION/frontend/src/app/features/video-wall/video-wall.component.html)
  - [landing.component.html](file:///d:/Project/myProject/AI_VISION/frontend/src/app/features/landing/landing.component.html)

> [!TIP]
> ควรใช้ `@defer` เพิ่มใน dashboard (charts), events (table), ai-studio (heavy views) เพื่อ reduce initial bundle

### ✅ Build Engine (ESBuild + Vite) — ใช้แล้ว
```json
// angular.json
"builder": "@angular/build:application"  // = ESBuild-based
```
- ใช้ `@angular/build:application` (ESBuild) ✅
- Unit test ใช้ Vitest (`@angular/build:unit-test` + [vitest.config.ts](file:///d:/Project/myProject/AI_VISION/frontend/vitest.config.ts)) ✅
- Dev server = Vite-based ✅

---

## 📋 3. Development Checklist

### ✅ ระยะเตรียมการ (Setup Phase)

| รายการ | สถานะ | รายละเอียด |
|--------|--------|------------|
| **Nx Workspace** | ❌ ยังไม่มี | ใช้ Angular CLI เดี่ยว |
| **Module Boundaries** | ❌ ยังไม่มี | ไม่มี `@nx/enforce-module-boundaries` หรือเทียบเท่า |
| **Design System** (`shared/ui`) | ✅ มี **43 components** | [shared/components/](file:///d:/Project/myProject/AI_VISION/frontend/src/app/shared/components) — form-field, paginator, data-table-toolbar, skeleton-loader, kpi-grid, statistics-card, filter-bar, etc. |
| **Shared Styles** | ✅ มี 6 SCSS files | [shared/styles/](file:///d:/Project/myProject/AI_VISION/frontend/src/app/shared/styles) — brand-motion, material-alignment, page-glass, section-rail |
| **ESLint** | ✅ ตั้งค่าเข้มงวด | [eslint.config.js](file:///d:/Project/myProject/AI_VISION/frontend/eslint.config.js) — angular-eslint + typescript-eslint + accessibility rules |
| **Prettier** | ✅ มี | Inline config ใน package.json |
| **Strict TypeScript** | ✅ | [tsconfig.json](file:///d:/Project/myProject/AI_VISION/frontend/tsconfig.json) — `strict: true`, `strictTemplates`, `noImplicitReturns` |
| **Generator / Scaffolding** | ❌ ยังไม่มี | ไม่พบ Nx generators หรือ custom schematics |

---

### ✅ ระยะพัฒนา (Scaling Phase)

| รายการ | สถานะ | รายละเอียด |
|--------|--------|------------|
| **OnPush Strategy** | 🟡 **~24 ไฟล์** | มีการใช้ `ChangeDetectionStrategy.OnPush` แต่ไม่ครบ 100% — ไม่ได้ enforce ผ่าน ESLint rule |
| **SignalStore** (@ngrx/signals) | ✅ มี 3 stores | [pipeline.store.ts](file:///d:/Project/myProject/AI_VISION/frontend/src/app/core/stores/pipeline.store.ts), [company.store.ts](file:///d:/Project/myProject/AI_VISION/frontend/src/app/core/stores/company.store.ts), [alarm.store.ts](file:///d:/Project/myProject/AI_VISION/frontend/src/app/core/stores/alarm.store.ts) |
| **Signal (Local State)** | ✅ 50+ ไฟล์ | ใช้ `signal()` สำหรับ local state อย่างแพร่หลาย |
| **HTTP Interceptors** | ✅ 2 interceptors | [auth.interceptor.ts](file:///d:/Project/myProject/AI_VISION/frontend/src/app/core/interceptors/auth.interceptor.ts) + [error.interceptor.ts](file:///d:/Project/myProject/AI_VISION/frontend/src/app/core/interceptors/error.interceptor.ts) (with throttle + i18n) |
| **Error Handling** | ✅ Global + Local | `GlobalErrorHandler` + error interceptor with status-aware toasts |
| **Storybook** | ❌ ยังไม่มี | ไม่พบ `@storybook/*` ใน dependencies |
| **i18n** | ✅ ngx-translate | EN + TH support, `MissingTranslationHandler`, [i18n-check.mjs](file:///d:/Project/myProject/AI_VISION/frontend/scripts/i18n-check.mjs) script |

> [!IMPORTANT]
> **OnPush ไม่ได้ enforce** — ปัจจุบันใช้ Zoneless ซึ่งทำให้ OnPush มีความสำคัญน้อยลง (Angular 21 Zoneless ใช้ signal-based CD อยู่แล้ว)  
> แต่ถ้าจะทำ best practice ครบ ควรเพิ่ม ESLint rule `@angular-eslint/prefer-on-push-component-change-detection`

---

### ✅ ระยะวางระบบ (DevOps Phase)

| รายการ | สถานะ | รายละเอียด |
|--------|--------|------------|
| **Affected Builds** | ❌ ยังไม่มี | ต้องใช้ Nx — ปัจจุบัน build ทั้ง project |
| **E2E Testing (Playwright)** | ✅ มี แต่น้อย | [playwright.config.ts](file:///d:/Project/myProject/AI_VISION/frontend/playwright.config.ts) + 2 specs (smoke + render-smoke) |
| **Unit Testing (Vitest)** | ✅ มี framework | [vitest.config.ts](file:///d:/Project/myProject/AI_VISION/frontend/vitest.config.ts) + coverage thresholds (40% stmts) |
| **Budget Control** | ✅ | `initial: 2MB warn / 5MB error` ใน angular.json |
| **Environment Management** | ✅ 2 environments | [environment.ts](file:///d:/Project/myProject/AI_VISION/frontend/src/environments/environment.ts) + [environment.prod.ts](file:///d:/Project/myProject/AI_VISION/frontend/src/environments/environment.prod.ts) |
| **Proxy Config** | ✅ | [proxy.conf.json](file:///d:/Project/myProject/AI_VISION/frontend/proxy.conf.json) — ใช้คู่กับ backend |

---

## 📊 สรุป Gap Analysis

### ✅ สิ่งที่ทำแล้วและดี (ไม่ต้องทำเพิ่ม)

| # | รายการ | หมายเหตุ |
|---|--------|----------|
| 1 | **Zoneless** | `provideZonelessChangeDetection()` ✅ |
| 2 | **ESBuild + Vite** | `@angular/build:application` ✅ |
| 3 | **Standalone Components** | 100% ทุก component เป็น standalone ✅ |
| 4 | **Lazy Loading** (Route-level) | ทุก route ใช้ `loadComponent`/`loadChildren` ✅ |
| 5 | **Multi-level Lazy** | cameras, settings, live, ai-studio, superadmin-ops ✅ |
| 6 | **SignalStore** | 3 global stores (pipeline, company, alarm) ✅ |
| 7 | **signal() / computed()** | แพร่หลายใน 50+ ไฟล์ ✅ |
| 8 | **HTTP Interceptors** | auth + error (with throttle + i18n) ✅ |
| 9 | **Design System** | 43 shared components ✅ |
| 10 | **ESLint + Prettier** | เข้มงวด + a11y rules ✅ |
| 11 | **Strict TypeScript** | `strict: true` + Angular strict templates ✅ |
| 12 | **Playwright E2E** | ตั้งค่าแล้ว ✅ |
| 13 | **Vitest + Coverage** | ตั้งค่าแล้ว + thresholds ✅ |
| 14 | **i18n** | EN + TH + missing handler ✅ |

### ❌ สิ่งที่ยังขาดอยู่ (ต้องทำเพิ่ม)

| # | รายการ | ผลกระทบ | ความยากในการเพิ่ม |
|---|--------|---------|------------------|
| 1 | **Nx Monorepo** | สูง — ไม่มี affected builds, module boundaries | 🔴 สูง (migration) |
| 2 | **Module Boundaries** (ESLint enforce) | กลาง — features อาจ cross-import | 🟡 กลาง |
| 3 | **Migrate `@Input()` → `input()`** | ต่ำ — technical debt | 🟢 ง่าย (23 ไฟล์) |
| 4 | **Migrate `@Output()` → `output()`** | ต่ำ — technical debt | 🟢 ง่าย (11 ไฟล์) |
| 5 | **เพิ่ม `@defer`** ในหน้าหนักๆ | กลาง — ลด initial load | 🟢 ง่าย |
| 6 | **Storybook** | กลาง — ไม่มี component catalogue | 🟡 กลาง |
| 7 | **Generator / Scaffolding** | กลาง — ไม่มี auto-scaffold | 🟡 กลาง |
| 8 | **OnPush enforce** (ESLint rule) | ต่ำ — Zoneless ช่วยอยู่แล้ว | 🟢 ง่าย |
| 9 | **E2E Coverage** | กลาง — มีแค่ 2 smoke tests | 🟡 ค่อยๆ เพิ่ม |
| 10 | **Caching Interceptor** | ต่ำ — ยังไม่มี HTTP cache layer | 🟢 ง่าย |

---

## 🎯 คำแนะนำตามลำดับความสำคัญ

### Phase 1 — Quick Wins (ทำได้เลย)
1. **Migrate `@Input()` → `input()` + `@Output()` → `output()`** — 34 ไฟล์ ส่วนใหญ่ใน shared components
2. **เพิ่ม `@defer`** ในหน้า Dashboard (charts), Events (table), AI Studio (heavy editors)
3. **เพิ่ม ESLint rule** `prefer-on-push-component-change-detection` (warn → error)

### Phase 2 — Structure Hardening
4. **สร้าง path aliases + import restriction** ใน `tsconfig.json` + ESLint — จำลอง module boundaries โดยไม่ต้องใช้ Nx
5. **เพิ่ม E2E specs** — login flow, dashboard, camera CRUD, pipeline CRUD
6. **สร้าง HTTP Caching interceptor** สำหรับ GET requests ที่ใช้บ่อย

### Phase 3 — Enterprise Scale (เมื่อจะขยายเกิน 50 หน้าจอ)
7. **Migrate to Nx** — `npx nx init` → แยก libs ตาม domain
8. **ตั้ง Storybook** — document 43 shared components
9. **สร้าง Nx Generator** — scaffold feature/component ใหม่ตามมาตรฐาน

> [!NOTE]
> **สรุป**: โปรเจกต์ปัจจุบันมี **tech stack พื้นฐานที่ดีมาก** (Zoneless, Signals, ESBuild, Lazy Loading, SignalStore)  
> สิ่งที่ขาดหลักๆ คือ **Nx Monorepo** กับ **Storybook** ซึ่งจะสำคัญเมื่อขยายไปหลายร้อยหน้าจอ  
> สำหรับ 22 features ปัจจุบัน โครงสร้าง Angular CLI + folder convention ที่มียังรับไหว
