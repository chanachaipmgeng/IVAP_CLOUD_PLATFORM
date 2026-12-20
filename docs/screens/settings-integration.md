# Settings — Data Integration — `settings-integration`

**อัปเดต:** 2026-12-20  
**Product Hub:** [`settings-integration`](../product-hub/ivap-product-overview.html#screens) · Snapshot: `docs/product-hub/screenshots/settings-integration.png`  
**Route:** `/app/settings/integration` · **Priority:** **P2**

---

## 1. Metadata

| ฟิลด์ | ค่า |
|-------|-----|
| **id** | `settings-integration` |
| **Layout shell** | `SettingsLayoutComponent` + `SettingsNavComponent` |
| **Wrapper** | `settings-integration.component.ts` |
| **Panel** | `integration-routing-panel.component.ts` (~1100 lines) |
| **Guard** | `settingsIntegrationGuard` |

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

Outbound data integration — HTTP webhook / Kafka, routing pipeline, media mode, payload mapping, test send, delivery preview

**Enterprise:** คู่กับ delivery logs (`/app/settings/delivery-logs`) — ดู blueprint `docs/data-integration-blueprint.md`

---

## 3. โครงสร้าง UI

```
SettingsSectionHeader (INTEGRATION_TAB)
IntegrationRoutingPanelComponent:
├── disabled banner (ถ้า data_integration flag OFF)
├── integrations table: name, pipelines filter, status, updated, actions
├── form panel (create/edit):
│   webhook template (attendance, gate, blacklist, people count, box count)
│   transport (http_webhook / kafka)
│   endpoint URL, auth, enabled toggle
│   pipeline filter (all / selected)
│   event type filter, identity / person id / box-count filter, status filter
│   media_delivery_mode (url / multipart / s3)
│   payload template + canonical field picker
│   routing rules / transforms
└── delivery log snippet / preview / test send
```

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| New integration | ปุ่ม | empty form |
| Edit row | icon | load into form |
| Save | submit | `EnterpriseService` upsert |
| Test send | icon | sample payload to endpoint |
| Preview | icon | payload preview dialog |
| Delete | icon | remove endpoint |
| Pipeline multi-select | mat-select | filter events routed |
| Webhook template | mat-select | fills event types, `mapped_v1`, and field map; URL and auth stay manual |
| Blacklist person IDs | text | empty sends unknown faces; listed IDs also send |

---

## 5. User flows

1. Settings → Data Integration (ต้อง flag + permission)
2. สร้าง webhook ส่ง event PPE ไป SIEM
3. หรือเลือกเทมเพลตลงเวลา / เปิดประตู / blacklist / นับคน / นับกล่อง แล้วใส่ URL ปลายทาง
4. Preview ตรวจ `facts` และ payload ที่แมปแล้ว เช่น `employee_id`
5. Test send → ตรวจ delivery log
6. Enable → production events flow

---

## 6. ฟอร์ม / Validation

Reactive `form` — URL required, transport-specific fields; canonical fields จาก `INTEGRATION_CANONICAL_FIELDS` รวมกลุ่ม `facts` (`person_id`, `plate`, `count_total`, `box_count`)

---

## 7. API / Services

| การกระทำ | Service |
|----------|---------|
| Integrations CRUD | `EnterpriseService` |
| Webhook templates | `GET /enterprise/integrations/templates` |
| Pipelines list | `PipelineService` |
| Test / preview / deliveries | enterprise integration APIs |
| Feature flag | `SystemFeaturesService.dataIntegration()` |

---

## 8. Guards / Redirects

`settingsIntegrationGuard`: `data_integration` ON **and** (`integrations:write` OR `settings:write`)  
ไม่ผ่าน → redirect `/app/settings`

---

## 9. Feature flags

| Flag | ผล |
|------|-----|
| `data_integration` | แสดง nav + เนื้อหา |
| RBAC | write permissions |

---

## 10. i18n

Prefix `INTEGRATION.*`, `SETTINGS.INTEGRATION_*`

---

## 11. Responsive

Table scroll; form sections stack mobile

---

## 12. Screenshots


| ไฟล์ | Viewport | หมายเหตุ |
|------|----------|----------|
| `settings-integration.png` | ~1184×814 (#main-content) | — |

**มาตรฐานแคป:** ดู [README.md](./README.md#มาตรฐาน-screenshot) · `..\..\scripts\capture-product-hub-screenshots.ps1 -Light` (จาก repo root)


---

## 13. Audit checklist

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| Flag off → banner | ☑ | |
| CRUD endpoint | ☐ | |
| Test send | ☐ | |
| Pipeline filter | ☑ | |
| Guard redirect | ☑ | |

---

## 14. Known gaps / backlog

- Panel ใหญ่ — logic รวมไฟล์เดียว; spec ไม่ duplicate blueprint ยาว
- Kafka ต้อง infra enterprise พร้อม
- เทมเพลตเปิดประตูส่งเลขทะเบียนเมื่อ detection มี `plate` หรือ `text` ยังไม่มีตัวอ่านตัวอักษรทะเบียนใน worker
- เทมเพลตนับกล่องนับ detection ที่ป้ายเป็น `box`
