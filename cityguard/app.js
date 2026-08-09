/* ╔══════════════════════════════════════════════════════════════════╗
   ║  CityGuard — App Logic & Data                                 ║
   ╚══════════════════════════════════════════════════════════════════╝ */

;(function () {
  'use strict';

  // ──────────────────────────────────────────
  // MOCK DATA
  // ──────────────────────────────────────────
  const ALERTS = [
    { id: 1, severity: 'critical', title: 'อุบัติเหตุจราจร', desc: 'รถชนท้าย 2 คัน — ถ.พหลโยธิน ซ.15', time: '10:38', type: 'accident', lat: 13.829, lng: 100.555 },
    { id: 2, severity: 'critical', title: 'ไฟไหม้อาคาร', desc: 'ตรวจพบควันหนา — ซ.รัชดา 36', time: '10:35', type: 'fire', lat: 13.810, lng: 100.572 },
    { id: 3, severity: 'warning', title: 'บุคคลต้องสงสัย', desc: 'พฤติกรรมผิดปกติ — สวนจตุจักร', time: '10:30', type: 'suspicious', lat: 13.800, lng: 100.555 },
    { id: 4, severity: 'info', title: 'จราจรหนาแน่น', desc: 'ถ.วิภาวดีขาเข้า ช้ามาก', time: '10:28', type: 'traffic', lat: 13.840, lng: 100.560 },
    { id: 5, severity: 'warning', title: 'น้ำท่วมถนน', desc: 'ระดับน้ำ 15 cm — ถ.ลาดพร้าว', time: '10:22', type: 'flood', lat: 13.790, lng: 100.580 },
    { id: 6, severity: 'info', title: 'กล้อง Offline', desc: 'CCTV #089 หยุดส่งสัญญาณ — โซน A5', time: '10:15', type: 'camera', lat: 13.815, lng: 100.545 },
  ];

  const CAMERAS = [
    { id: 'CAM-001', name: 'แยกพหลโยธิน', online: true, lat: 13.827, lng: 100.553 },
    { id: 'CAM-002', name: 'สวนจตุจักร N', online: true, lat: 13.802, lng: 100.554 },
    { id: 'CAM-003', name: 'สถานี BTS หมอชิต', online: true, lat: 13.804, lng: 100.551 },
    { id: 'CAM-004', name: 'วิภาวดี ตอน 3', online: false, lat: 13.838, lng: 100.562 },
    { id: 'CAM-005', name: 'รัชดาภิเษก 36', online: true, lat: 13.812, lng: 100.570 },
    { id: 'CAM-006', name: 'ลาดพร้าว 71', online: true, lat: 13.792, lng: 100.578 },
    { id: 'CAM-007', name: 'ดินแดง แยก 3', online: true, lat: 13.765, lng: 100.546 },
    { id: 'CAM-008', name: 'อนุสาวรีย์ฯ', online: false, lat: 13.770, lng: 100.540 },
  ];

  const DRONES = [
    { id: 'D-01', lat: 13.825, lng: 100.548, status: 'พร้อม' },
    { id: 'D-03', lat: 13.806, lng: 100.560, status: 'พร้อม' },
    { id: 'D-05', lat: 13.835, lng: 100.570, status: 'กำลังบิน' },
    { id: 'D-07', lat: 13.818, lng: 100.550, status: 'กำลังบิน' },
  ];

  const INFRA_MARKERS = [
    { type: 'water', icon: 'water_drop', lat: 13.820, lng: 100.540, label: 'สถานีสูบน้ำ A' },
    { type: 'electric', icon: 'electric_bolt', lat: 13.815, lng: 100.565, label: 'สถานีไฟฟ้า B3' },
    { type: 'traffic', icon: 'traffic', lat: 13.830, lng: 100.558, label: 'สัญญาณไฟ #128' },
  ];

  const RISK_ZONES = [
    { lat: 13.828, lng: 100.556, radius: 500, color: '#ef4444', level: 'critical' },
    { lat: 13.810, lng: 100.573, radius: 400, color: '#f59e0b', level: 'warning' },
    { lat: 13.795, lng: 100.580, radius: 350, color: '#06b6d4', level: 'moderate' },
    { lat: 13.840, lng: 100.562, radius: 300, color: '#f59e0b', level: 'warning' },
  ];

  const SOP_ITEMS = [
    { text: 'แจ้ง 191 (ตำรวจ)', desc: 'ส่งพิกัดและรายละเอียดเหตุ', auto: true },
    { text: 'แจ้ง 199 (ดับเพลิง)', desc: 'แจ้งสถานีดับเพลิงใกล้ที่สุด', auto: true },
    { text: 'สั่งโดรนไปจุดเกิดเหตุ', desc: 'D-07 กำลังบินไป (ETA 2 นาที)', auto: true },
    { text: 'ปิดถนนรอบจุดเกิดเหตุ', desc: 'แจ้ง จส.100 และ สวพ.91', auto: false },
    { text: 'แจ้งโรงพยาบาลเตรียมพร้อม', desc: 'โรงพยาบาลรามาธิบดี (ใกล้สุด)', auto: false },
    { text: 'บันทึกเหตุการณ์ในระบบ', desc: 'จัดทำรายงานเหตุ CG-2024-0847', auto: false },
  ];

  const DISPATCH_DRONES = [
    { name: 'D-07', status: 'กำลังบินไปจุดเกิดเหตุ', eta: 'ETA 2:14' },
    { name: 'D-01', status: 'พร้อมบิน — Standby', eta: '—' },
    { name: 'D-03', status: 'พร้อมบิน — Standby', eta: '—' },
  ];

  // ──────────────────────────────────────────
  // STATE
  // ──────────────────────────────────────────
  let currentMode = 'normal'; // normal | incident | war
  let map;
  let cameraLayer, droneLayer, infraLayer, riskLayer, routeLayer;
  const layerToggles = { heatmap: true, drones: true, cameras: true, infra: true };

  // ──────────────────────────────────────────
  // INIT
  // ──────────────────────────────────────────
  document.addEventListener('DOMContentLoaded', () => {
    initClock();
    initMap();
    renderAlerts();
    renderCameras();
    renderSOP();
    renderDispatch();
    bindModeButtons();
    bindMapControls();
    bindSopInteractions();
    bindGreenLane();
    bindIncidentClose();
    bindWarClose();
    startFooterMetrics();
    // initial layer paint
    paintMapLayers();
  });

  // ──────────────────────────────────────────
  // CLOCK
  // ──────────────────────────────────────────
  function initClock() {
    const el = document.getElementById('headerClock');
    const dateEl = document.getElementById('footDate');
    function tick() {
      const now = new Date();
      el.textContent = now.toLocaleTimeString('th-TH', { hour12: false });
      dateEl.textContent = now.toLocaleDateString('th-TH', {
        year: 'numeric', month: 'short', day: 'numeric', weekday: 'short'
      });
    }
    tick();
    setInterval(tick, 1000);
  }

  // ──────────────────────────────────────────
  // MAP (Leaflet)
  // ──────────────────────────────────────────
  function initMap() {
    map = L.map('cityMap', {
      center: [13.815, 100.560],
      zoom: 14,
      zoomControl: true,
      attributionControl: false,
    });

    // Dark tile layer
    L.tileLayer('https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png', {
      maxZoom: 19,
    }).addTo(map);

    cameraLayer = L.layerGroup().addTo(map);
    droneLayer = L.layerGroup().addTo(map);
    infraLayer = L.layerGroup().addTo(map);
    riskLayer = L.layerGroup().addTo(map);
    routeLayer = L.layerGroup().addTo(map);
  }

  function paintMapLayers() {
    // Risk zones (heatmap-like circles)
    riskLayer.clearLayers();
    if (layerToggles.heatmap) {
      RISK_ZONES.forEach(z => {
        L.circle([z.lat, z.lng], {
          radius: z.radius,
          color: z.color,
          fillColor: z.color,
          fillOpacity: 0.18,
          weight: 1,
          className: 'cg-risk-zone',
        }).addTo(riskLayer);
      });
    }

    // Cameras
    cameraLayer.clearLayers();
    if (layerToggles.cameras) {
      CAMERAS.forEach(cam => {
        const icon = L.divIcon({
          className: 'cg-marker-camera',
          html: `<span class="material-icons-round">videocam</span>`,
          iconSize: [24, 24],
          iconAnchor: [12, 12],
        });
        L.marker([cam.lat, cam.lng], { icon })
          .bindTooltip(`<b>${cam.name}</b><br>${cam.online ? '🟢 Online' : '🔴 Offline'}`, {
            className: 'cg-tooltip', direction: 'top', offset: [0, -14]
          })
          .addTo(cameraLayer);
      });
    }

    // Drones
    droneLayer.clearLayers();
    if (layerToggles.drones) {
      DRONES.forEach(d => {
        const icon = L.divIcon({
          className: 'cg-marker-drone',
          html: `<span class="material-icons-round">flight</span>`,
          iconSize: [28, 28],
          iconAnchor: [14, 14],
        });
        L.marker([d.lat, d.lng], { icon })
          .bindTooltip(`<b>${d.id}</b><br>${d.status}`, {
            className: 'cg-tooltip', direction: 'top', offset: [0, -16]
          })
          .addTo(droneLayer);
      });
    }

    // Infra
    infraLayer.clearLayers();
    if (layerToggles.infra) {
      INFRA_MARKERS.forEach(i => {
        const icon = L.divIcon({
          className: 'cg-marker-infra',
          html: `<span class="material-icons-round">${i.icon}</span>`,
          iconSize: [22, 22],
          iconAnchor: [11, 11],
        });
        L.marker([i.lat, i.lng], { icon })
          .bindTooltip(i.label, { className: 'cg-tooltip', direction: 'top', offset: [0, -12] })
          .addTo(infraLayer);
      });
    }
  }

  function paintIncidentMarker(alert) {
    const icon = L.divIcon({
      className: 'cg-marker-incident',
      html: `<span class="material-icons-round">crisis_alert</span>`,
      iconSize: [32, 32],
      iconAnchor: [16, 16],
    });
    L.marker([alert.lat, alert.lng], { icon })
      .bindTooltip(`🚨 ${alert.title}`, { className: 'cg-tooltip', direction: 'top', offset: [0, -18], permanent: true })
      .addTo(riskLayer);
  }

  function paintEmergencyRoute() {
    routeLayer.clearLayers();
    const coords = [
      [13.845, 100.558],
      [13.840, 100.558],
      [13.835, 100.557],
      [13.832, 100.556],
      [13.829, 100.555],
    ];
    L.polyline(coords, {
      color: '#10b981',
      weight: 5,
      opacity: 0.8,
      dashArray: '12 8',
      className: 'cg-emergency-route',
    }).addTo(routeLayer);

    // ambulance marker at start
    const ambIcon = L.divIcon({
      className: 'cg-marker-drone',
      html: `<span class="material-icons-round" style="color:#10b981;">local_hospital</span>`,
      iconSize: [28, 28],
      iconAnchor: [14, 14],
    });
    L.marker(coords[0], { icon: ambIcon })
      .bindTooltip('🚑 รถกู้ภัย — กำลังมา', { className: 'cg-tooltip', direction: 'top', permanent: true })
      .addTo(routeLayer);
  }

  // ──────────────────────────────────────────
  // RENDER: Alerts
  // ──────────────────────────────────────────
  function renderAlerts() {
    const list = document.getElementById('alertList');
    list.innerHTML = '';
    ALERTS.forEach((a, i) => {
      const card = document.createElement('div');
      card.className = 'cg-alert-card';
      card.style.animationDelay = `${i * 0.08}s`;
      card.innerHTML = `
        <div class="cg-alert-card__severity cg-alert-card__severity--${a.severity}"></div>
        <div class="cg-alert-card__body">
          <div class="cg-alert-card__title">
            <span class="material-icons-round" style="font-size:0.85rem;color:${
              a.severity === 'critical' ? 'var(--accent-red)' :
              a.severity === 'warning' ? 'var(--accent-orange)' : 'var(--accent-cyan)'
            }">
              ${a.severity === 'critical' ? 'error' : a.severity === 'warning' ? 'warning' : 'info'}
            </span>
            ${a.title}
          </div>
          <div class="cg-alert-card__desc">${a.desc}</div>
          <div class="cg-alert-card__time">${a.time}</div>
        </div>
      `;
      card.addEventListener('click', () => {
        map.flyTo([a.lat, a.lng], 16, { duration: 1 });
      });
      list.appendChild(card);
    });
  }

  // ──────────────────────────────────────────
  // RENDER: Camera Grid
  // ──────────────────────────────────────────
  function renderCameras() {
    const grid = document.getElementById('cameraGrid');
    grid.innerHTML = '';
    CAMERAS.forEach(cam => {
      const tile = document.createElement('div');
      tile.className = 'cg-camera-tile';
      tile.innerHTML = `
        <div class="cg-camera-tile__feed">
          <div style="display:flex;flex-direction:column;align-items:center;">
            <span class="material-icons-round">videocam</span>
            <span>${cam.id}</span>
          </div>
        </div>
        <div class="cg-camera-tile__label">
          <span class="cg-camera-tile__dot ${cam.online ? '' : 'cg-camera-tile__dot--offline'}"></span>
          ${cam.name}
        </div>
      `;
      tile.addEventListener('click', () => {
        map.flyTo([cam.lat, cam.lng], 17, { duration: 0.8 });
      });
      grid.appendChild(tile);
    });
  }

  // ──────────────────────────────────────────
  // RENDER: SOP Checklist
  // ──────────────────────────────────────────
  function renderSOP() {
    const list = document.getElementById('sopList');
    list.innerHTML = '';
    SOP_ITEMS.forEach((item, i) => {
      const el = document.createElement('div');
      el.className = `cg-sop-item${item.auto ? ' auto done' : ''}`;
      el.dataset.index = i;
      el.innerHTML = `
        <div class="cg-sop-item__check">
          <span class="material-icons-round">check</span>
        </div>
        <div class="cg-sop-item__body">
          <div class="cg-sop-item__title">${item.text}</div>
          <div class="cg-sop-item__desc">${item.desc}</div>
          ${item.auto ? '<span class="cg-sop-item__auto-badge">⚡ ระบบจัดการแล้ว</span>' : ''}
        </div>
      `;
      list.appendChild(el);
    });
    updateSopProgress();
  }

  function updateSopProgress() {
    const items = document.querySelectorAll('.cg-sop-item');
    const done = document.querySelectorAll('.cg-sop-item.done').length;
    const badge = document.getElementById('sopProgress');
    badge.textContent = `${done}/${items.length}`;
  }

  function bindSopInteractions() {
    document.getElementById('sopList').addEventListener('click', e => {
      const item = e.target.closest('.cg-sop-item');
      if (!item || item.classList.contains('auto')) return;
      item.classList.toggle('done');
      updateSopProgress();
    });

    document.getElementById('sopConfirm').addEventListener('click', () => {
      document.querySelectorAll('.cg-sop-item:not(.auto)').forEach(el => el.classList.add('done'));
      updateSopProgress();
      showToast('success', 'SOP ยืนยันแล้ว', 'รายการปฏิบัติงานทั้งหมดเสร็จสิ้น');
    });
  }

  // ──────────────────────────────────────────
  // RENDER: Dispatch
  // ──────────────────────────────────────────
  function renderDispatch() {
    const list = document.getElementById('dispatchList');
    list.innerHTML = '';
    DISPATCH_DRONES.forEach((d, i) => {
      const card = document.createElement('div');
      card.className = 'cg-dispatch-card';
      card.style.animationDelay = `${i * 0.12}s`;
      card.innerHTML = `
        <div class="cg-dispatch-card__icon">
          <span class="material-icons-round">flight</span>
        </div>
        <div class="cg-dispatch-card__info">
          <div class="cg-dispatch-card__name">${d.name}</div>
          <div class="cg-dispatch-card__status">${d.status}</div>
        </div>
        <div class="cg-dispatch-card__eta">${d.eta}</div>
      `;
      list.appendChild(card);
    });
  }

  // ──────────────────────────────────────────
  // MODE SWITCHING
  // ──────────────────────────────────────────
  function bindModeButtons() {
    document.querySelectorAll('.cg-mode-tab').forEach(btn => {
      btn.addEventListener('click', () => switchMode(btn.dataset.mode));
    });
  }

  function switchMode(mode) {
    currentMode = mode;

    // Tab active state
    document.querySelectorAll('.cg-mode-tab').forEach(btn => {
      btn.classList.toggle('active', btn.dataset.mode === mode);
      btn.setAttribute('aria-selected', btn.dataset.mode === mode);
    });

    // Body class
    document.body.classList.remove('mode-normal', 'mode-incident', 'mode-war');
    document.body.classList.add(`mode-${mode}`);

    // Status chip
    const statusChip = document.querySelector('.cg-status-chip');
    statusChip.className = 'cg-status-chip';
    if (mode === 'normal') {
      statusChip.classList.add('cg-status-chip--online');
      statusChip.querySelector('span:last-child').textContent = 'ระบบพร้อม';
    } else if (mode === 'incident') {
      statusChip.classList.add('cg-status-chip--danger');
      statusChip.querySelector('span:last-child').textContent = 'เหตุการณ์ตรวจพบ!';
    } else {
      statusChip.classList.add('cg-status-chip--danger');
      statusChip.querySelector('span:last-child').textContent = '⚠ ฉุกเฉินสูงสุด';
    }

    // Footer mode label
    const footerLabel = document.getElementById('footerModeLabel');
    const footerDot = footerLabel.querySelector('.cg-pulse-dot');
    if (mode === 'normal') {
      footerDot.className = 'cg-pulse-dot cg-pulse-dot--green';
      footerLabel.innerHTML = '';
      footerLabel.appendChild(footerDot);
      footerLabel.append(' โหมดเฝ้าระวังปกติ — Proactive Vigilance');
    } else if (mode === 'incident') {
      footerDot.className = 'cg-pulse-dot cg-pulse-dot--orange';
      footerLabel.innerHTML = '';
      footerLabel.appendChild(footerDot);
      footerLabel.append(' ตอบสนองเหตุ — Zero-Click Response');
    } else {
      footerDot.className = 'cg-pulse-dot cg-pulse-dot--red';
      footerLabel.innerHTML = '';
      footerLabel.appendChild(footerDot);
      footerLabel.append(' ⚠ โหมดฉุกเฉินสูงสุด — WAR MODE');
    }

    // Panels visibility
    const sopPanel = document.getElementById('sopPanel');
    const dispatchPanel = document.getElementById('dispatchPanel');
    const emergencyPanel = document.getElementById('emergencyPanel');
    const incidentPopup = document.getElementById('incidentPopup');
    const warOverlay = document.getElementById('warOverlay');

    sopPanel.hidden = (mode === 'normal');
    dispatchPanel.hidden = (mode === 'normal');
    emergencyPanel.hidden = (mode !== 'war');
    incidentPopup.hidden = (mode === 'normal');
    warOverlay.hidden = true; // war overlay only opens on click

    // Map changes per mode
    routeLayer.clearLayers();
    riskLayer.clearLayers();
    paintMapLayers();

    if (mode === 'incident' || mode === 'war') {
      const incAlert = ALERTS[0];
      paintIncidentMarker(incAlert);
      map.flyTo([incAlert.lat, incAlert.lng], 16, { duration: 1.2 });
      showToast('danger', '🚨 เหตุการณ์ตรวจพบ!', `${incAlert.title} — ${incAlert.desc}`);
    }

    if (mode === 'war') {
      paintEmergencyRoute();
      showToast('danger', '⚠ WAR MODE เปิดใช้งาน', 'ระบบฉุกเฉินสูงสุด — ควบคุมเส้นทางฉุกเฉินพร้อม');
    }
  }

  // ──────────────────────────────────────────
  // MAP CONTROLS
  // ──────────────────────────────────────────
  function bindMapControls() {
    const keys = ['heatmap', 'drones', 'cameras', 'infra'];
    const btns = [
      document.getElementById('btnHeatmap'),
      document.getElementById('btnDrones'),
      document.getElementById('btnCameras'),
      document.getElementById('btnInfra'),
    ];

    btns.forEach((btn, i) => {
      btn.classList.add('active');
      btn.addEventListener('click', () => {
        layerToggles[keys[i]] = !layerToggles[keys[i]];
        btn.classList.toggle('active', layerToggles[keys[i]]);
        paintMapLayers();
      });
    });
  }

  // ──────────────────────────────────────────
  // GREEN LANE
  // ──────────────────────────────────────────
  function bindGreenLane() {
    const btn = document.getElementById('btnGreenLane');
    const status = document.getElementById('greenWaveStatus');
    const fill = document.getElementById('greenWaveFill');
    const text = document.getElementById('greenWaveText');

    btn.addEventListener('click', () => {
      btn.disabled = true;
      btn.style.opacity = '0.6';
      status.hidden = false;

      let pct = 0;
      const interval = setInterval(() => {
        pct += Math.random() * 12 + 3;
        if (pct >= 100) {
          pct = 100;
          clearInterval(interval);
          text.textContent = '✅ ไฟเขียวตลอดสาย — 14/14 จุดเปิดแล้ว';
          text.style.color = 'var(--accent-green)';
          showToast('success', '✅ Green Wave เปิดแล้ว', 'ไฟเขียวตลอดสาย 14 จุด — รถกู้ภัยเข้าถึงได้แล้ว');
          btn.style.opacity = '1';
        } else {
          text.textContent = `กำลังเปิดไฟเขียว... ${Math.round(pct)}%`;
        }
        fill.style.width = `${pct}%`;
      }, 200);
    });
  }

  // ──────────────────────────────────────────
  // INCIDENT POPUP
  // ──────────────────────────────────────────
  function bindIncidentClose() {
    document.getElementById('closeIncidentPopup').addEventListener('click', () => {
      document.getElementById('incidentPopup').hidden = true;
    });
  }

  // ──────────────────────────────────────────
  // WAR MODE AR OVERLAY
  // ──────────────────────────────────────────
  function bindWarClose() {
    document.getElementById('closeWarOverlay').addEventListener('click', () => {
      document.getElementById('warOverlay').hidden = true;
    });

    // Clicking on camera tile in war mode opens AR overlay
    document.getElementById('cameraGrid').addEventListener('click', () => {
      if (currentMode === 'war') {
        document.getElementById('warOverlay').hidden = false;
      }
    });
  }

  // ──────────────────────────────────────────
  // TOAST
  // ──────────────────────────────────────────
  function showToast(type, title, desc) {
    const container = document.getElementById('toastContainer');
    const toast = document.createElement('div');
    toast.className = `cg-toast cg-toast--${type}`;
    toast.innerHTML = `
      <span class="material-icons-round cg-toast__icon" style="color:${
        type === 'danger' ? 'var(--accent-red)' :
        type === 'success' ? 'var(--accent-green)' : 'var(--accent-cyan)'
      }">
        ${type === 'danger' ? 'crisis_alert' : type === 'success' ? 'check_circle' : 'info'}
      </span>
      <div class="cg-toast__body">
        <div class="cg-toast__title">${title}</div>
        <div class="cg-toast__desc">${desc}</div>
      </div>
    `;
    container.appendChild(toast);

    setTimeout(() => {
      toast.style.animation = 'toastOut 0.4s ease-in forwards';
      toast.addEventListener('animationend', () => toast.remove());
    }, 5000);
  }

  // ──────────────────────────────────────────
  // FOOTER METRICS (simulated)
  // ──────────────────────────────────────────
  function startFooterMetrics() {
    function update() {
      document.getElementById('footCpu').textContent = `${(25 + Math.random() * 20).toFixed(0)}%`;
      document.getElementById('footRam').textContent = `${(5.5 + Math.random() * 2).toFixed(1)} GB`;
      document.getElementById('footNet').textContent = `${(100 + Math.random() * 80).toFixed(0)} Mbps`;
    }
    update();
    setInterval(update, 3000);
  }

  // ──────────────────────────────────────────
  // LIVE SIMULATION (periodic new alerts)
  // ──────────────────────────────────────────
  const LIVE_EVENTS = [
    { severity: 'info', title: 'เคลื่อนไหวตรวจพบ', desc: 'ตรวจจับการเคลื่อนไหวผิดปกติ — Cam #201' },
    { severity: 'warning', title: 'รถหยุดผิดปกติ', desc: 'รถหยุดนานกว่า 5 นาที ถ.สุขุมวิท 71' },
    { severity: 'info', title: 'ฝูงชนหนาแน่น', desc: 'ตรวจพบความหนาแน่นสูง — สี่แยกอโศก' },
    { severity: 'critical', title: 'บุคคลทำร้ายร่างกาย', desc: 'AI ตรวจพบท่าทางรุนแรง — ซ.ทองหล่อ' },
  ];
  let liveIdx = 0;

  setInterval(() => {
    if (currentMode === 'normal') return;

    const ev = LIVE_EVENTS[liveIdx % LIVE_EVENTS.length];
    liveIdx++;

    const now = new Date();
    const time = now.toLocaleTimeString('th-TH', { hour12: false, hour: '2-digit', minute: '2-digit' });

    // Prepend to alert list
    const list = document.getElementById('alertList');
    const card = document.createElement('div');
    card.className = 'cg-alert-card';
    card.innerHTML = `
      <div class="cg-alert-card__severity cg-alert-card__severity--${ev.severity}"></div>
      <div class="cg-alert-card__body">
        <div class="cg-alert-card__title">
          <span class="material-icons-round" style="font-size:0.85rem;color:${
            ev.severity === 'critical' ? 'var(--accent-red)' :
            ev.severity === 'warning' ? 'var(--accent-orange)' : 'var(--accent-cyan)'
          }">
            ${ev.severity === 'critical' ? 'error' : ev.severity === 'warning' ? 'warning' : 'info'}
          </span>
          ${ev.title}
        </div>
        <div class="cg-alert-card__desc">${ev.desc}</div>
        <div class="cg-alert-card__time">${time}</div>
      </div>
    `;
    list.insertBefore(card, list.firstChild);

    // Update badge
    const badge = document.getElementById('alertBadge');
    badge.textContent = parseInt(badge.textContent) + 1;

    // Update stat
    const statAlerts = document.getElementById('statAlerts');
    statAlerts.textContent = parseInt(statAlerts.textContent) + 1;

    // Toast for critical
    if (ev.severity === 'critical') {
      showToast('danger', `🚨 ${ev.title}`, ev.desc);
    }
  }, 8000);

})();
