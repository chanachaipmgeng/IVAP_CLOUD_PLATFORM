# 🔍 IVAP Frontend — UI/UX Comprehensive Audit & Improvement Plan

> **Scope:** ทุกหน้าจอใน Angular 21 frontend (29+ routes) ตรวจสอบตาม M3 design system, tokens, accessibility, i18n, performance และ UX consistency

---

## Executive Summary

ภาพรวมระบบ **มีมาตรฐาน M3 ที่ดีมาก** — มี design tokens (`--ivap-m3-*`), shared components (KPI grid, paginator, view toggle, form field directive), brand motion system, และ theme toggle ครบ อย่างไรก็ตาม มีจุดที่ควรปรับปรุงใน **7 หมวดหลัก** ที่จะทำให้ระบบมี consistency สูงขึ้น, maintenance ง่ายขึ้น, และ UX ดีขึ้นอย่างชัดเจน

---

## 📊 สรุปผลวิเคราะห์รายหน้าจอ

### ✅ = ผ่านมาตรฐาน | ⚠️ = ควรปรับ | ❌ = ต้องแก้ไข

| # | หน้าจอ | M3 Zone | Design Tokens | i18n | Page Header | KPI Grid | Paginator | Accessibility |
|---|--------|---------|---------------|------|-------------|----------|-----------|---------------|
| 1 | **Landing** | ✅ `ivap-m3-native` | ⚠️ hardcoded in CTA SCSS | ✅ | N/A | N/A | N/A | ⚠️ |
| 2 | **Login** | ✅ `ivap-m3-native` | ⚠️ inline icon sizing | ✅ | N/A | N/A | N/A | ✅ |
| 3 | **Register** | ✅ | ⚠️ same as login | ✅ | N/A | N/A | N/A | ✅ |
| 4 | **Forgot Password** | ✅ | ✅ | ✅ | N/A | N/A | N/A | ✅ |
| 5 | **Dashboard** | ✅ `.ivap-app-shell` | ❌ **16 files** with hardcoded `rgba()` | ✅ | ✅ custom | ✅ | N/A | ⚠️ |
| 6 | **Events** | ✅ | ❌ inline `rgba()` banners | ✅ | ✅ `app-page-header` | ✅ | ✅ | ⚠️ |
| 7 | **Pipelines** | ✅ | ❌ inline `rgba()` in stat chips | ✅ | ✅ `app-page-header` | N/A | ✅ | ⚠️ |
| 8 | **Cameras / List** | ✅ | ⚠️ some inline backgrounds | ✅ | ❌ ไม่มี `app-page-header` | N/A | ✅ | ✅ |
| 9 | **Cameras / Health** | ✅ | ✅ | ✅ | ⚠️ | N/A | N/A | ✅ |
| 10 | **Live Hub** | ✅ section rail | ✅ | ✅ | ✅ | N/A | N/A | ✅ |
| 11 | **Live Stream** | ✅ | ✅ | ✅ | ✅ | N/A | N/A | ✅ |
| 12 | **Video Wall** | ✅ | ⚠️ | ✅ | ✅ | N/A | N/A | ⚠️ |
| 13 | **Playback** | ✅ | ⚠️ inline backgrounds | ✅ | ✅ | N/A | N/A | ✅ |
| 14 | **Face Monitor** | ✅ | ⚠️ | ✅ | ✅ | ✅ | N/A | ⚠️ |
| 15 | **Analytics** | ✅ | ⚠️ inline `rgba()` | ✅ | ✅ | ✅ | N/A | ✅ |
| 16 | **Locations** | ✅ | ❌ inline cyan | ✅ | ⚠️ manual header | N/A | N/A | ✅ |
| 17 | **E-Map** | ✅ | ✅ | ✅ | ✅ | N/A | N/A | ✅ |
| 18 | **Algorithms** | ✅ | ⚠️ | ✅ | ✅ | N/A | N/A | ✅ |
| 19 | **AI Models** | ✅ | ⚠️ | ✅ | ✅ | N/A | ✅ | ✅ |
| 20 | **Profile** | ✅ | ⚠️ inline background | ✅ | ⚠️ | N/A | N/A | ✅ |
| 21 | **Company** | ✅ | ✅ | ✅ | ✅ | N/A | N/A | ✅ |
| 22 | **Users** | ✅ | ⚠️ | ✅ | ✅ | N/A | ✅ | ✅ |
| 23 | **Settings (8 sub)** | ✅ section rail | ✅ | ✅ | ✅ | N/A | ⚠️ | ✅ |
| 24 | **AI Studio (5 sub)** | ✅ section rail | ⚠️ | ✅ | ✅ | ✅ | ✅ | ✅ |
| 25 | **Superadmin (7 sub)** | ✅ section rail | ⚠️ | ✅ | ✅ | N/A | ✅ | ✅ |
| 26 | **Error 404/403/500** | ✅ | ✅ | ✅ | N/A | N/A | N/A | ✅ |

---

## 🚨 หมวดที่ 1: Hardcoded Colors (ระดับ HIGH — 16+ ไฟล์)

### ปัญหา
เกือบทุก feature page ใช้ inline `rgba(6, 182, 212, …)` / `rgba(245, 158, 11, …)` / `rgba(16, 185, 129, …)` ใน template แทนที่จะใช้ design tokens หรือ utility classes

### ไฟล์ที่มีปัญหา (HTML templates)

| ไฟล์ | จำนวน inline rgba | ตัวอย่างค่า |
|------|-------------------|-------------|
| [dashboard.component.html](file:///d:/Project/myProject/AI_VISION/frontend/apps/frontend/src/app/features/dashboard/dashboard.component.html) | ~8 | `rgba(6, 182, 212, 0.08)` |
| [event-list.component.html](file:///d:/Project/myProject/AI_VISION/frontend/apps/frontend/src/app/features/events/event-list.component.html) | ~10 | `rgba(245, 158, 11, 0.1)`, `rgba(16,185,129,0.15)` |
| [pipeline-list.component.html](file:///d:/Project/myProject/AI_VISION/frontend/apps/frontend/src/app/features/pipelines/pipeline-list.component.html) | ~12 | `rgba(34, 197, 94, 0.12)`, `rgba(251, 113, 133, 0.12)` |
| [analytics.component.html](file:///d:/Project/myProject/AI_VISION/frontend/apps/frontend/src/app/features/analytics/analytics.component.html) | ~4 | mixed |
| [location-list.component.html](file:///d:/Project/myProject/AI_VISION/frontend/apps/frontend/src/app/features/locations/location-list.component.html) | ~3 | |
| [algorithm-store.component.html](file:///d:/Project/myProject/AI_VISION/frontend/apps/frontend/src/app/features/algorithms/algorithm-store.component.html) | ~3 | |
| AI Studio (4 files) | ~8 รวม | dataset, training, playground |
| Superadmin (3 files) | ~6 รวม | global-models, platform-users, audit-logs |

### ไฟล์ที่มีปัญหา (SCSS files)

| ไฟล์ | ปัญหา |
|------|-------|
| [dashboard.component.scss](file:///d:/Project/myProject/AI_VISION/frontend/apps/frontend/src/app/features/dashboard/dashboard.component.scss#L53-L76) | `rgba(6, 182, 212, …)` ใน chip classes |
| [event-list.component.scss](file:///d:/Project/myProject/AI_VISION/frontend/apps/frontend/src/app/features/events/event-list.component.scss) | hardcoded colors |
| [pipeline-dialog.component.scss](file:///d:/Project/myProject/AI_VISION/frontend/apps/frontend/src/app/features/pipelines/pipeline-dialog.component.scss) | hardcoded cyan |
| AI Studio (4 SCSS files) | playground, datasets, training |

### แนวทางแก้ไข

**เพิ่ม semantic CSS classes** ใน global styles (เช่น `styles.scss` หรือ `page-glass.scss`):

```scss
// — Notification/Status banners —
.ivap-banner { /* base banner styles */ }
.ivap-banner--info { /* cyan accent */ }
.ivap-banner--warning { /* orange accent */ }
.ivap-banner--success { /* green accent */ }
.ivap-banner--error { /* red accent */ }

// — Stat chips —
.ivap-stat-chip { /* base */ }
.ivap-stat-chip--success { /* green */ }
.ivap-stat-chip--warning { /* orange */ }
.ivap-stat-chip--error { /* red */ }
.ivap-stat-chip--info { /* cyan */ }
```

> **Effort estimate:** ~3-4 ชม. สร้าง global classes + ~4-6 ชม. แทนที่ inline styles ทั้งหมด

---

## ⚠️ หมวดที่ 2: Inline Style Proliferation (ระดับ MEDIUM)

### ปัญหา
Templates หลายหน้ามี inline `style="..."` จำนวนมากสำหรับ:
- Icon sizing: `style="font-size: 14px; width: 14px; height: 14px;"` (ซ้ำกัน ~20+ แห่ง)
- Color assignment: `style="color: var(--accent-cyan);"` (ใช้ได้แต่ Tailwind class `text-cyan` สั้นกว่า)
- Background chips: `style="background: rgba(...)"`

### ตัวอย่างที่พบบ่อย

```html
<!-- login.component.html — ซ้ำกัน 3 ครั้ง -->
<mat-icon style="color: var(--accent-cyan); font-size: 14px; width: 14px; height: 14px;">
  verified_user
</mat-icon>
```

### แนวทางแก้ไข

1. **Icon sizing** → ใช้ M3 token: `class="!text-sm !w-3.5 !h-3.5"` หรือสร้าง utility `mat-icon--sm`
2. **BoilerPlate color** → ใช้ Tailwind utility ที่มีอยู่แล้ว: `text-cyan`, `text-muted`, `text-green`
3. **Background chips** → ย้ายไป SCSS หรือ global utility classes

> **Effort estimate:** ~4-5 ชม.

---

## ❌ หมวดที่ 3: Page Header Inconsistency (ระดับ HIGH)

### ปัญหา
มี shared component `app-page-header` ที่ดีอยู่แล้ว แต่บางหน้าใช้ manual header

| หน้าจอ | วิธีปัจจุบัน | ควรเป็น |
|--------|------------|---------|
| **Camera List** | Manual `<div>` + `<p>` hint text | `<app-page-header titleKey="CAMERAS.TITLE">` |
| **Locations** | Manual header + inline button | `<app-page-header>` |
| **Profile** | ไม่มี header ชัดเจน | `<app-page-header>` + subtitle |
| **Dashboard** | Custom `page-header` classes | ✅ ถูกต้อง (custom เพราะมี chips) |

### แนวทางแก้ไข

Refactor Camera List, Locations, Profile ให้ใช้ `<app-page-header>` เหมือน Events / Pipelines

> **Effort estimate:** ~2 ชม.

---

## ⚠️ หมวดที่ 4: Banner & Alert Pattern ไม่ Standard (ระดับ MEDIUM)

### ปัญหา
Banners สำหรับ WebSocket live updates, pending items, playback filters, bulk selection ฯลฯ ถูกเขียนซ้ำในหลายหน้า (Dashboard, Events, Pipelines) ด้วย inline styles

### รายละเอียด

```html
<!-- ซ้ำกัน ~6 แห่ง ใน 3 ไฟล์ -->
<div
  class="flex flex-wrap items-center justify-between gap-3 rounded-xl px-4 py-3 text-sm"
  style="background: rgba(245, 158, 11, 0.1); border: 1px solid rgba(245, 158, 11, 0.35);"
>
```

```html
<!-- Bulk selection bar — ซ้ำ Events + Pipelines -->
<div
  class="flex flex-wrap items-center justify-between gap-3 rounded-xl px-4 py-3 text-sm"
  style="background: rgba(6, 182, 212, 0.08); border: 1px solid rgba(6, 182, 212, 0.3);"
>
```

### แนวทางแก้ไข

1. **สร้าง `IvapBannerComponent`** (shared component) รับ `tone: 'info' | 'warning' | 'success' | 'error'`
2. **สร้าง `IvapBulkBarComponent`** สำหรับ bulk selection UI ที่ซ้ำกัน
3. **Banner ใน Dashboard** สำหรับ live refresh สามารถใช้ pattern เดียวกัน

> **Effort estimate:** ~3-4 ชม.

---

## ⚠️ หมวดที่ 5: Missing / Partial i18n Strings (ระดับ MEDIUM)

### ปัญหา
Landing hero มี static English text (decorative ซึ่งอาจตั้งใจ) แต่มีบาง strings ที่ควรย้ายเข้า i18n:

| ไฟล์ | String | ควรเป็น |
|------|--------|---------|
| [landing-hero.component.html](file:///d:/Project/myProject/AI_VISION/frontend/apps/frontend/src/app/features/landing/landing-hero.component.html#L50) | `IVAP Vision · Platform` | i18n หรือ branding constant |
| [landing-hero.component.html](file:///d:/Project/myProject/AI_VISION/frontend/apps/frontend/src/app/features/landing/landing-hero.component.html#L63-L97) | `CAM-01 · LOBBY`, `PPE Violation` | ✅ decorative (OK) |
| [landing-hero.component.html](file:///d:/Project/myProject/AI_VISION/frontend/apps/frontend/src/app/features/landing/landing-hero.component.html#L103-L116) | `Feeds`, `Alerts`, `Accuracy`, `AI Models` | ควรเป็น translate pipe |
| [landing-cta.component.html](file:///d:/Project/myProject/AI_VISION/frontend/apps/frontend/src/app/features/landing/landing-cta.component.html#L8-L9) | `Ready to secure...`, `Book a demo...` | ❌ ต้องย้ายเข้า i18n |
| [landing-cta.component.html](file:///d:/Project/myProject/AI_VISION/frontend/apps/frontend/src/app/features/landing/landing-cta.component.html#L12-L16) | `Book a Demo`, `View Pricing Plans` | ❌ ต้องย้ายเข้า i18n |

### แนวทางแก้ไข
เพิ่ม translation keys ใน `en.json` / `th.json` และใช้ `{{ ... | translate }}` pipe

> **Effort estimate:** ~1-2 ชม.

---

## ⚠️ หมวดที่ 6: Accessibility Gaps (ระดับ MEDIUM-HIGH)

### พบปัญหา

| หน้าจอ | ปัญหา | ความรุนแรง |
|--------|-------|-----------|
| **Dashboard** alarm tiles | `role="button"` แต่ไม่มี `aria-label` per-item ชัดเจน (มี `attr.aria-label` แล้ว ✅) | Low |
| **Events** bulk buttons | Custom styled `mat-flat-button` ด้วย `!important` overrides — screen reader อ่านได้ แต่ contrast ratio อาจไม่ผ่าน WCAG AA ที่ `rgba(16,185,129,0.15)` | Medium |
| **Pipelines** stat chips | `<button>` ไม่มี `role` แต่มี `(click)` — OK semantically | Low |
| **Landing** cam grid | `aria-hidden="true"` ✅ ถูกต้อง | ✅ |
| **Video Wall** | Missing `aria-label` on grid cells | Medium |
| **Face Monitor** | ต้องตรวจสอบ live feed a11y | Medium |

### แนวทางแก้ไข

1. ตรวจ contrast ratio ของ bulk action buttons ใน light mode
2. เพิ่ม `aria-live="polite"` ที่เหมาะสมสำหรับ live event tiles
3. ตรวจ keyboard navigation ใน Video Wall grid

> **Effort estimate:** ~2-3 ชม.

---

## 🔧 หมวดที่ 7: Component Standardization Opportunities (ระดับ MEDIUM)

### 7.1 Camera List ไม่มี page header

[camera-list.component.html](file:///d:/Project/myProject/AI_VISION/frontend/apps/frontend/src/app/features/cameras/camera-list.component.html#L1-L6) เริ่มด้วย `<p>` hint text แทน `<app-page-header>`:

```html
<!-- ปัจจุบัน -->
<p class="text-xs max-w-2xl ...">
  <mat-icon>info</mat-icon>
  {{ 'CAMERAS.GRID_HINT' | translate }}
</p>

<!-- ควรเป็น -->
<app-page-header titleKey="CAMERAS.TITLE" subtitleKey="CAMERAS.GRID_HINT">
  <div actions>...</div>
</app-page-header>
```

### 7.2 Bulk Selection Bar ซ้ำกัน

Events + Pipelines มี bulk selection bar ที่คล้ายกันมาก (icon, selected count, action buttons) ควรสร้างเป็น `IvapBulkActionBarComponent`

### 7.3 Status Chips ซ้ำกัน

Pipeline stat chips (Running/Stopped/Error) ใน header ถูกเขียน inline — ควรเป็น shared component `IvapStatusChipGroupComponent`

### 7.4 Live Badge Pattern

Live WebSocket badge (`<span>...animate-pulse... LIVE</span>`) ปรากฏใน Dashboard, Pipelines, Events — ควรเป็น `<app-live-badge>` component

### 7.5 CTA Section ของ Landing

[landing-cta.component.html](file:///d:/Project/myProject/AI_VISION/frontend/apps/frontend/src/app/features/landing/landing-cta.component.html#L12-L15) — ลิงก์ทั้ง "Book a Demo" และ "View Pricing Plans" ชี้ไปที่ `/auth/login` ซึ่งไม่ถูกต้อง ควร:
- "Book a Demo" → `/register` หรือ external calendar link
- "View Pricing Plans" → `/pricing` (ถ้ามี) หรือ anchor link ในหน้า landing

### 7.6 Events Table ใช้ Custom Grid แทน mat-table

[event-list.component.html](file:///d:/Project/myProject/AI_VISION/frontend/apps/frontend/src/app/features/events/event-list.component.html#L489-L603) — Table mode ใช้ custom CSS grid + CDK virtual scroll แทน `mat-table` (เพื่อ performance — OK) แต่ header style ใช้ `uppercase tracking-wide` ซึ่งขัดกับ M3 standard (normal-case, 14px weight-500):

```html
<!-- ปัจจุบัน -->
<div class="... text-xs font-semibold uppercase tracking-wide"
     style="border-color: var(--glass-border); color: var(--text-secondary);">

<!-- ควรเปลี่ยน -->
<div class="... text-sm font-medium tracking-normal"
     style="border-color: var(--mat-sys-outline-variant); color: var(--mat-sys-on-surface-variant);">
```

---

## 📋 Proposed Changes (จัดลำดับความสำคัญ)

### Phase 1: Global Utilities & Tokens (Foundation) — ~4 ชม.

#### [NEW] `shared/styles/ivap-banners.scss`
- สร้าง `.ivap-banner`, `.ivap-banner--info/warning/success/error`
- สร้าง `.ivap-stat-chip`, `.ivap-stat-chip--*`
- สร้าง `.ivap-bulk-bar`

#### [MODIFY] [styles.scss](file:///d:/Project/myProject/AI_VISION/frontend/apps/frontend/src/styles.scss)
- Import `ivap-banners.scss`
- เพิ่ม icon sizing utility classes (`.mat-icon--xs`, `.mat-icon--sm`)

---

### Phase 2: Hardcoded Color Cleanup — ~6 ชม.

#### [MODIFY] Dashboard
- [dashboard.component.html](file:///d:/Project/myProject/AI_VISION/frontend/apps/frontend/src/app/features/dashboard/dashboard.component.html) — แทน inline `rgba()` banners ด้วย `.ivap-banner--*`
- [dashboard.component.scss](file:///d:/Project/myProject/AI_VISION/frontend/apps/frontend/src/app/features/dashboard/dashboard.component.scss) — แทน hardcoded chip colors ด้วย `color-mix(in srgb, var(--accent-*) ..., transparent)`

#### [MODIFY] Events
- [event-list.component.html](file:///d:/Project/myProject/AI_VISION/frontend/apps/frontend/src/app/features/events/event-list.component.html) — แทน inline banners + bulk bar

#### [MODIFY] Pipelines
- [pipeline-list.component.html](file:///d:/Project/myProject/AI_VISION/frontend/apps/frontend/src/app/features/pipelines/pipeline-list.component.html) — แทน stat chips + bulk bar + inline colors

#### [MODIFY] อีก ~12 ไฟล์
- Analytics, Locations, Algorithms, AI Models, AI Studio (4), Superadmin (3), Profile

---

### Phase 3: Component Standardization — ~4 ชม.

#### [MODIFY] Camera List
- เพิ่ม `<app-page-header>` แทน manual header

#### [MODIFY] Locations
- เพิ่ม `<app-page-header>` แทน manual header

#### [MODIFY] Events table header
- เปลี่ยน uppercase → M3 normal-case typography

#### [MODIFY] Landing CTA
- Fix broken links (`/auth/login` → `/register`)
- เพิ่ม i18n keys

---

### Phase 4: Shared Components (Optional Enhancement) — ~6 ชม.

#### [NEW] `shared/components/ivap-banner/`
- `IvapBannerComponent` — reusable status banner

#### [NEW] `shared/components/ivap-bulk-bar/`
- `IvapBulkActionBarComponent` — reusable bulk selection bar

#### [NEW] `shared/components/live-badge/`
- `LiveBadgeComponent` — reusable WebSocket live indicator

---

### Phase 5: i18n & Accessibility Polish — ~3 ชม.

#### [MODIFY] Landing CTA
- ย้าย hardcoded English strings เข้า translation files

#### [MODIFY] Landing Hero metrics
- `Feeds`, `Alerts`, `Accuracy`, `AI Models` → translate pipe

#### [MODIFY] Events/Pipelines bulk buttons
- ตรวจ/ปรับ contrast ratio ให้ผ่าน WCAG AA

---

## Open Questions

> [!IMPORTANT]
> **Landing CTA Links:** "Book a Demo" และ "View Pricing Plans" ทั้งคู่ชี้ไปที่ `/auth/login` — ต้องการให้ชี้ไปที่ไหน? (เช่น `/register`, external Calendly link, หรือ `/pricing`)

> [!IMPORTANT]
> **Scope ของการแก้ไข:** ต้องการให้ทำทั้ง 5 Phase หรือเลือก Phase ไหนก่อน? Phase 1-3 จะให้ผลกระทบสูงสุดโดยใช้เวลาน้อย (~14 ชม.)

> [!NOTE]
> **Landing Hero static text:** `CAM-01 · LOBBY`, `PPE Violation` ฯลฯ เป็น decorative text ที่มี `aria-hidden="true"` — ถือว่า OK หรือต้องการให้แปลด้วย?

> [!NOTE]
> **Events virtual scroll vs mat-table:** ปัจจุบัน table mode ใช้ CDK virtual scroll (ดีสำหรับ performance กับ 200+ rows) — ต้องการเปลี่ยนกลับเป็น mat-table หรือแค่แก้ typography ให้ตรง M3?

---

## Verification Plan

### Automated Tests
```bash
# Frontend build check
cd frontend && npx nx build frontend

# Ensure no regressions
cd frontend && npx nx test frontend
```

### Manual Verification
- ✅ Toggle dark/light theme — ตรวจว่า banners/chips เปลี่ยนสีถูกต้อง
- ✅ ตรวจ responsive layout ที่ 320px, 768px, 1280px, 1920px
- ✅ Verify WCAG AA contrast ratio บน bulk action buttons
- ✅ ตรวจ i18n switching (en/th) บน Landing CTA
