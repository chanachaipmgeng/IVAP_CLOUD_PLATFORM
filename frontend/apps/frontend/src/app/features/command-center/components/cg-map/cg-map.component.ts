import {
  AfterViewInit,
  Component,
  ElementRef,
  OnDestroy,
  ViewChild,
  effect,
  inject,
  input,
  output,
  signal,
} from '@angular/core';
import { Router } from '@angular/router';
import { TranslateModule } from '@ngx-translate/core';
import type * as Leaflet from 'leaflet';

import { ThemeService } from '@app/core/services/theme.service';
import {
  CgLayerToggles,
  CgLiveAlert,
  CgMapCamera,
  CgMapLocation,
  CgMode,
  CgRiskZone,
} from '@app/features/command-center/models/command-center.models';

const DARK_TILES = 'https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png';
const LIGHT_TILES = 'https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png';

@Component({
  selector: 'app-cg-map',
  standalone: true,
  imports: [TranslateModule],
  host: { class: 'block w-full h-full relative min-h-0' },
  templateUrl: './cg-map.component.html',
  styleUrl: './cg-map.component.scss',
})
export class CgMapComponent implements AfterViewInit, OnDestroy {
  private readonly theme = inject(ThemeService);
  private readonly router = inject(Router);

  readonly mode = input<CgMode>('normal');
  readonly cameras = input<CgMapCamera[]>([]);
  readonly locations = input<CgMapLocation[]>([]);
  readonly riskZones = input<CgRiskZone[]>([]);
  readonly layerToggles = input<CgLayerToggles>({
    heatmap: true,
    cameras: true,
    locations: true,
  });
  readonly flyTo = input<{ lat: number; lng: number; zoom?: number; nonce: number } | null>(null);
  readonly placingCameraId = input<string | null>(null);
  readonly showIncidentPopup = input(false);
  readonly activeIncident = input<CgLiveAlert | null>(null);
  readonly mapCenter = input<[number, number]>([13.7563, 100.5018]);
  readonly handlingIncident = input(false);

  readonly placeAt = output<{ lat: number; lng: number }>();
  readonly cameraSelected = output<CgMapCamera>();
  readonly closeIncident = output<void>();
  readonly openFocus = output<void>();
  readonly resolveIncident = output<'handled' | 'dismissed'>();
  readonly layerToggle = output<keyof CgLayerToggles>();
  readonly flyToConsumed = output<void>();

  @ViewChild('mapContainer', { static: true }) mapEl!: ElementRef<HTMLDivElement>;

  /** Leaflet module — loaded on demand so landing/login stay free of the map chunk. */
  private L: typeof import('leaflet') | null = null;
  private map!: Leaflet.Map;
  private tileLayer!: Leaflet.TileLayer;
  private cameraLayer!: Leaflet.LayerGroup;
  private locationLayer!: Leaflet.LayerGroup;
  private riskLayer!: Leaflet.LayerGroup;
  private clickHandler: ((e: Leaflet.LeafletMouseEvent) => void) | null = null;
  private destroyed = false;

  readonly hoverCam = signal<CgMapCamera | null>(null);
  readonly hoverPos = signal<{ x: number; y: number } | null>(null);

  readonly controls: { key: keyof CgLayerToggles; icon: string; labelKey: string }[] = [
    { key: 'heatmap', icon: 'layers', labelKey: 'COMMAND_CENTER.LAYER_HEATMAP' },
    { key: 'cameras', icon: 'videocam', labelKey: 'COMMAND_CENTER.LAYER_CAMERAS' },
    { key: 'locations', icon: 'location_on', labelKey: 'COMMAND_CENTER.LAYER_LOCATIONS' },
  ];

  private readonly paintEffect = effect(() => {
    this.cameras();
    this.locations();
    this.riskZones();
    this.layerToggles();
    this.mode();
    this.activeIncident();
    if (!this.map || !this.L) return;
    this.paintMapLayers();
  });

  private readonly flyEffect = effect(() => {
    const target = this.flyTo();
    if (!this.map || !target) return;
    this.map.flyTo([target.lat, target.lng], target.zoom ?? 16, { duration: 1 });
    this.flyToConsumed.emit();
  });

  private readonly themeEffect = effect(() => {
    const t = this.theme.theme();
    if (!this.map || !this.tileLayer) return;
    this.tileLayer.setUrl(t === 'light' ? LIGHT_TILES : DARK_TILES);
  });

  private readonly placeEffect = effect(() => {
    const placing = this.placingCameraId();
    if (!this.map) return;
    if (this.clickHandler) {
      this.map.off('click', this.clickHandler);
      this.clickHandler = null;
    }
    this.map.getContainer().style.cursor = placing ? 'crosshair' : '';
    if (placing) {
      this.clickHandler = (e: Leaflet.LeafletMouseEvent) => {
        this.placeAt.emit({ lat: e.latlng.lat, lng: e.latlng.lng });
      };
      this.map.on('click', this.clickHandler);
    }
  });

  ngAfterViewInit(): void {
    void this.initMap().then(() => {
      if (!this.destroyed) this.paintMapLayers();
    });
  }

  ngOnDestroy(): void {
    this.destroyed = true;
    if (this.clickHandler && this.map) {
      this.map.off('click', this.clickHandler);
    }
    this.map?.remove();
  }

  onToggleLayer(key: keyof CgLayerToggles): void {
    this.layerToggle.emit(key);
  }

  clearHover(): void {
    this.hoverCam.set(null);
    this.hoverPos.set(null);
  }

  openLive(cam: CgMapCamera): void {
    if (cam.pipelineId) {
      void this.router.navigate(['/app/live', cam.pipelineId]);
    }
  }

  private async initMap(): Promise<void> {
    const L = await import('leaflet');
    if (this.destroyed) return;
    this.L = L;

    const center = this.mapCenter();
    this.map = L.map(this.mapEl.nativeElement, {
      center,
      zoom: 14,
      zoomControl: true,
      attributionControl: false,
    });

    this.tileLayer = L.tileLayer(
      this.theme.theme() === 'light' ? LIGHT_TILES : DARK_TILES,
      { maxZoom: 19 },
    ).addTo(this.map);

    this.cameraLayer = L.layerGroup().addTo(this.map);
    this.locationLayer = L.layerGroup().addTo(this.map);
    this.riskLayer = L.layerGroup().addTo(this.map);

    // Fix tile sizing when container was hidden / flex-resized.
    setTimeout(() => this.map?.invalidateSize(), 80);
  }

  private paintMapLayers(): void {
    const L = this.L;
    if (!this.map || !L) return;
    const toggles = this.layerToggles();

    this.riskLayer.clearLayers();
    if (toggles.heatmap) {
      for (const z of this.riskZones()) {
        L.circle([z.lat, z.lng], {
          radius: z.radius,
          color: z.color,
          fillColor: z.color,
          fillOpacity: 0.18,
          weight: 1,
        }).addTo(this.riskLayer);
      }
    }

    this.cameraLayer.clearLayers();
    if (toggles.cameras) {
      for (const cam of this.cameras()) {
        const badge =
          cam.pendingCount > 0
            ? `<span class="cg-marker-badge">${cam.pendingCount > 99 ? '99+' : cam.pendingCount}</span>`
            : '';
        const icon = L.divIcon({
          className: `cg-marker-camera ${cam.online ? 'is-online' : 'is-offline'}`,
          html: `<span class="material-icons">videocam</span>${badge}`,
          iconSize: [28, 28],
          iconAnchor: [14, 14],
        });
        const marker = L.marker([cam.lat, cam.lng], { icon });
        marker.on('mouseover', (e) => {
          const orig = (e as Leaflet.LeafletMouseEvent).originalEvent as MouseEvent;
          this.hoverCam.set(cam);
          this.hoverPos.set({ x: orig.clientX, y: orig.clientY });
        });
        marker.on('mouseout', () => this.clearHover());
        marker.on('click', () => {
          this.cameraSelected.emit(cam);
          this.openLive(cam);
        });
        marker.addTo(this.cameraLayer);
      }
    }

    this.locationLayer.clearLayers();
    if (toggles.locations) {
      for (const loc of this.locations()) {
        const icon = L.divIcon({
          className: 'cg-marker-location',
          html: '<span class="material-icons">location_on</span>',
          iconSize: [24, 24],
          iconAnchor: [12, 22],
        });
        L.marker([loc.lat, loc.lng], { icon })
          .bindTooltip(loc.name, { direction: 'top', offset: [0, -20] })
          .addTo(this.locationLayer);
      }
    }

    if (this.mode() === 'incident' && this.activeIncident()) {
      const inc = this.activeIncident()!;
      if (inc.lat != null && inc.lng != null) {
        const icon = L.divIcon({
          className: 'cg-marker-incident',
          html: '<span class="material-icons">crisis_alert</span>',
          iconSize: [32, 32],
          iconAnchor: [16, 16],
        });
        L.marker([inc.lat, inc.lng], { icon }).addTo(this.riskLayer);
      }
    }
  }
}
