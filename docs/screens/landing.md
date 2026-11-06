# Landing — `landing`

**อัปเดต:** 2026-06-16  
**Product Hub:** [`landing`](../product-hub/ivap-product-overview.html#screens) · Snapshot: `docs/product-hub/screenshots/landing.png`

---

## 1. Metadata

| ฟิลด์ | ค่า |
|-------|-----|
| **id** | `landing` |
| **Route** | `/` |
| **Role** | `public` |
| **Priority** | P2 (marketing) — หน้าแรกที่ prospect / ผู้ใช้ใหม่เห็น |
| **Auth** | ไม่ต้อง login |
| **Layout shell** | `landing-page` (standalone — ไม่ใช้ tenant/superadmin shell) |
| **Component หลัก** | `frontend/apps/frontend/src/app/features/landing/landing.component.ts` |
| **Guard** | `landingRedirectGuard` — redirect ถ้า authenticated แล้ว |

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

หน้า marketing สาธารณะของ IVAP Vision — แนะนำแพลตฟอร์ม Video Analytics แบบ multi-tenant นำผู้เยี่ยมชมไป **เข้าสู่ระบบ** หรือ **ขอสิทธิ์ใช้งาน** โดยไม่ต้อง login

**ผู้ใช้เป้าหมาย:** prospect, ผู้ใช้ที่ logout แล้ว, ลิงก์จาก one-pager / sales deck

---

## 3. โครงสร้าง UI

```
landing-page (ivap-m3-native)
├── landing-page__backdrop
│   ├── app-aurora-backdrop (tone="m3")
│   ├── scan + vignette (decorative)
├── app-landing-header
├── main.landing-page__main
│   ├── app-landing-hero
│   ├── @defer app-landing-features      (#features)
│   ├── @defer app-landing-how-it-works  (#how-it-works)
│   ├── @defer app-landing-about         (#about)
│   └── app-landing-footer
```

| Section | Component | Anchor / ID | หมายเหตุ |
|---------|-----------|-------------|----------|
| Backdrop | `AuroraBackdropComponent` | — | brand motion M3, ไม่มี app shell |
| Header | `landing-header` | `#top` | sticky, scrolled state |
| Hero | `landing-hero` | — | badge, stats, CTA หลัก |
| Features | `landing-features` | `#features` | tablist 6 ฟีเจอร์ + mock frame / webp |
| How it works | `landing-how-it-works` | `#how-it-works` | 5 steps แนวนอน |
| About | `landing-about` | `#about` | ข้อความ + 4 highlights |
| Footer | `landing-footer` | — | CTA ซ้ำ + copyright |

**ข้อมูลฟีเจอร์ 6 รายการ** (`landing.models.ts` → `LANDING_FEATURES`): live, face, dashboard, analytics, studio, models — ภาพ optional ที่ `/assets/landing/*.webp`

**ขั้นตอน 5 รายการ** (`LANDING_STEPS`): ลงทะเบียนกล้อง → pipeline → inference → แจ้งเตือน → dashboard

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| Header nav (desktop) | คลิก Features / How / About | `scrollIntoView` smooth ไป `#features`, `#how-it-works`, `#about` |
| Header brand | คลิก | scroll กลับ `#top` |
| Language switcher | เปลี่ยนภาษา | TH/EN ผ่าน `LanguageSwitcherComponent` |
| Theme toggle | คลิก | สลับ dark/light (`ThemeService`) |
| ปุ่ม «เข้าสู่ระบบ» (header, hero, footer) | คลิก | `routerLink="/login"` |
| ปุ่ม «ขอสิทธิ์» / register CTA | คลิก | `routerLink="/register"` |
| Hero «สำรวจฟีเจอร์» | คลิก | scroll ไป `#features` |
| Features tabs | คลิก tab | สลับ preview + copy ตาม `activeIndex` |
| Mobile hamburger | toggle | เปิด/ปิด `#landing-mobile-menu` (nav แนวตั้ง) |
| Mobile nav links | คลิก | scroll + ปิด menu |

---

## 5. User flows

### Happy path (ผู้เยี่ยมชมใหม่)

1. เปิด `/` → เห็น hero + CTA
2. scroll หรือใช้ nav ดู features / how-it-works / about
3. คลิก «เข้าสู่ระบบ» → `/login`

### Edge cases

| กรณี | พฤติกรรมที่คาดหวัง |
|------|-------------------|
| มี JWT valid อยู่ | `landingRedirectGuard` → superadmin `/superadmin/companies` หรือ tenant `/app/dashboard` |
| JWT หมดอายุแต่ยังอยู่ใน storage | guard ลบ token แล้วแสดง landing |
| ภาพ webp โหลดไม่สำเร็จ | fallback placeholder ตาม `mockLabelKey` |
| Sections ใต้ hero | `@defer (on viewport)` — โหลดเมื่อ scroll เข้า viewport (ลด initial bundle) |
| `prefers-reduced-motion` | animation ใน landing-effects ลดลง (ถ้ามี rule ใน SCSS) |

---

## 6. ฟอร์ม / Validation

ไม่มีฟอร์ม — หน้า informational + CTA links เท่านั้น

---

## 7. API / Services

ไม่เรียก API โดยตรงบนหน้า landing

| Service | ใช้เมื่อ |
|---------|----------|
| `ThemeService` | toggle ธีม |
| `TranslateService` | i18n |
| `Title` | `setTitle('IVAP Vision')` ใน `ngOnInit` |

---

## 8. Guards / Redirects

| เงื่อนไข | ปลายทาง |
|----------|---------|
| ไม่ authenticated | แสดง landing (`return true`) |
| authenticated + role `superadmin` | `/superadmin/companies` |
| authenticated + role อื่น | `/app/dashboard` |

ไฟล์: `frontend/apps/frontend/src/app/core/guards/landing-redirect.guard.ts`

---

## 9. Feature flags

ไม่มี feature flag เฉพาะหน้า landing — เปิดสาธารณะเสมอ

---

## 10. i18n

| Prefix | ใช้ใน |
|--------|-------|
| `LANDING.*` | hero, nav, features, how, about, footer, CTA |
| `COMMON.THEME_TOGGLE` | ปุ่มธีม header |

ตัวอย่าง key: `LANDING.HERO_TITLE_LINE1`, `LANDING.NAV_FEATURES`, `LANDING.CTA_LOGIN`, `LANDING.FEATURES_TITLE`, `LANDING.HOW_TITLE`, `LANDING.ABOUT_TITLE`, `LANDING.FOOTER_CTA_TITLE`

ไฟล์: `frontend/apps/frontend/src/assets/i18n/th.json`, `en.json`

---

## 11. Responsive

| Breakpoint | พฤติกรรม |
|------------|----------|
| Desktop (≥768px) | nav แนวนอนใน header; ปุ่ม login แสดง (`sm:!inline-flex`); ไม่มี hamburger |
| Mobile (&lt;768px) | ซ่อน inline nav; แสดง hamburger + dropdown menu; CTA register ยังอยู่ header |
| Features grid | tabs + preview stack ตาม SCSS ใน `landing-features.component.scss` |
| Hero CTA | ปุ่ม stack บนจอแคบ |

Header scroll: `headerScrolled` เมื่อ `window.scrollY > 24` → class `landing-header--scrolled`

---

## 12. Screenshots


| ไฟล์ | Viewport | หมายเหตุ |
|------|----------|----------|
| `landing.png` | 1440×… (full-page) | **full-page** (hero → footer) — ไม่ต้อง login |
| `landing-mobile.png` | 390×844 | optional — hero + header menu เปิด |

**มาตรฐานแคป:** ดู [README.md](./README.md#มาตรฐาน-screenshot) · `..\..\scripts\capture-product-hub-screenshots.ps1 -Light` (จาก repo root)


---

## 13. Audit checklist

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| CTA login/register ไป route ถูก | ☑ | `/login`, `/register` |
| Nav anchor scroll ถึง section | ☑ | ids: features, how-it-works, about |
| Mobile menu เปิด/ปิด + scroll ปิด menu | ☑ | `landing-header.component.ts` |
| ภาษาไทย default ครบ section หลัก | ☑ | ตรวจ key `LANDING.*` |
| Authenticated redirect ถูก role | ☑ | guard |
| ภาพ features fallback เมื่อ webp ขาด | ☑ | `onImageError` |
| Lazy sections โหลดเมื่อ scroll | ☑ | `@defer (on viewport)` |
| Light theme อ่านง่าย | ☐ | smoke 1 ครั้งก่อน go-live |

---

## 14. Known gaps / backlog

- ยังไม่มี spec ละเอียดหน้า `/register` (CTA ชี้ไปแล้ว)
- Landing ไม่รวมใน UI audit 34 route (เฉพาะ authenticated app routes) — พิจารณาเพิ่ม public batch ใน `ui-audit.mjs`
- SEO meta / Open Graph ยัง minimal (มีแค่ `Title`)
