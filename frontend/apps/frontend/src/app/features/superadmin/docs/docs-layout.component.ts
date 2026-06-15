import { Component } from '@angular/core';
import { RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { TranslateModule } from '@ngx-translate/core';
import { MatIconModule } from '@angular/material/icon';
import { MatListModule } from '@angular/material/list';

@Component({
  selector: 'app-docs-layout',
  standalone: true,
  imports: [RouterOutlet, TranslateModule, RouterLink, RouterLinkActive, MatIconModule, MatListModule],
  template: `
    <div class="layout">
      <nav class="side">
        <div class="brand">IVAP Docs Hub</div>
        <div class="brand-sub">{{ 'DOCS_HUB.SUBTITLE' | translate }}</div>
        
        @for (group of navGroups; track group.titleKey) {
          <div class="nav-group">{{ group.titleKey | translate }}</div>
          @for (item of group.items; track item.path) {
            <a
              [routerLink]="item.path"
              routerLinkActive="active-item"
            >
              <mat-icon>{{ item.icon }}</mat-icon>
              <span>{{ item.labelKey | translate }}</span>
            </a>
          }
        }
      </nav>
      
      <div class="content">
        <router-outlet />
      </div>
    </div>
  `,
  styles: [`
    :host {
      display: block;
      --bg: #0a0e17;
      --bg-card: #111827;
      --bg-inset: #0f1628;
      --border: rgba(6, 182, 212, 0.22);
      --cyan: #22d3ee;
      --purple: #a78bfa;
      --muted: #94a3b8;
      --text: #e2e8f0;
      --nav-w: 220px;
    }
    .layout {
      display: grid;
      grid-template-columns: var(--nav-w) 1fr;
      height: 100vh;
      background: var(--bg);
      color: var(--text);
      font-family: "Segoe UI", "Sarabun", "Tahoma", sans-serif;
    }
    nav.side {
      position: sticky;
      top: 0;
      height: 100vh;
      overflow-y: auto;
      background: rgba(10, 14, 23, 0.96);
      border-right: 1px solid var(--border);
      padding: 16px 12px 24px;
    }
    nav.side .brand {
      font-size: 0.95rem;
      font-weight: 700;
      color: var(--cyan);
      margin-bottom: 4px;
    }
    nav.side .brand-sub { font-size: 0.7rem; color: var(--muted); margin-bottom: 14px; }
    nav.side a {
      display: flex;
      align-items: center;
      gap: 6px;
      font-size: 0.78rem;
      color: var(--muted);
      text-decoration: none;
      padding: 6px 10px;
      border-radius: 6px;
      margin-bottom: 2px;
    }
    nav.side a mat-icon { font-size: 16px; width: 16px; height: 16px; line-height: 16px; }
    nav.side a:hover, nav.side a.active-item { color: var(--cyan); background: rgba(34, 211, 238, 0.08); }
    nav.side .nav-group {
      font-size: 0.65rem;
      text-transform: uppercase;
      letter-spacing: 0.06em;
      color: var(--purple);
      margin: 12px 10px 4px;
    }
    .content { min-width: 0; height: 100vh; overflow-y: auto; display: flex; flex-direction: column; }
    @media (max-width: 900px) {
      .layout { grid-template-columns: 1fr; }
      nav.side { position: relative; height: auto; border-right: none; border-bottom: 1px solid var(--border); }
    }
  `]
})
export class DocsLayoutComponent {
  readonly navGroups = [
    {
      titleKey: 'DOCS_HUB.GROUP_OVERVIEW',
      items: [
        { path: '/superadmin/docs/product-overview', icon: 'book', labelKey: 'DOCS_HUB.PRODUCT_OVERVIEW' },
        { path: '/superadmin/docs/plan-kanban', icon: 'view_kanban', labelKey: 'DOCS_HUB.PLAN_KANBAN' },
      ],
    },
    {
      titleKey: 'DOCS_HUB.GROUP_ARCHITECTURE',
      items: [
        { path: '/superadmin/docs/architecture', icon: 'account_tree', labelKey: 'DOCS_HUB.ARCHITECTURE' },
        { path: '/superadmin/docs/database-models', icon: 'storage', labelKey: 'DOCS_HUB.DATABASE_MODELS' },
        { path: '/superadmin/docs/data-integration', icon: 'hub', labelKey: 'DOCS_HUB.DATA_INTEGRATION' },
      ],
    },
    {
      titleKey: 'DOCS_HUB.GROUP_FRONTEND',
      items: [
        { path: '/superadmin/docs/frontend-ui-chrome', icon: 'web', labelKey: 'DOCS_HUB.FRONTEND_UI_CHROME' },
        { path: '/superadmin/docs/frontend-structure', icon: 'code', labelKey: 'DOCS_HUB.FRONTEND_STRUCTURE' },
        { path: '/superadmin/docs/pipeline-ux', icon: 'schema', labelKey: 'DOCS_HUB.PIPELINE_UX' },
      ],
    },
    {
      titleKey: 'DOCS_HUB.GROUP_BACKEND',
      items: [
        { path: '/superadmin/docs/api-websocket', icon: 'api', labelKey: 'DOCS_HUB.API_WEBSOCKET' },
        { path: '/superadmin/docs/api-versioning', icon: 'route', labelKey: 'DOCS_HUB.API_VERSIONING' },
        { path: '/superadmin/docs/env-redis-worker', icon: 'dns', labelKey: 'DOCS_HUB.ENV_REDIS_WORKER' },
      ],
    },
    {
      titleKey: 'DOCS_HUB.GROUP_AI',
      items: [
        { path: '/superadmin/docs/training-guidelines', icon: 'model_training', labelKey: 'DOCS_HUB.TRAINING_GUIDELINES' },
        { path: '/superadmin/docs/face-recognition', icon: 'face', labelKey: 'DOCS_HUB.FACE_RECOGNITION' },
      ],
    },
    {
      titleKey: 'DOCS_HUB.GROUP_OPS',
      items: [
        { path: '/superadmin/docs/admin-manual', icon: 'admin_panel_settings', labelKey: 'DOCS_HUB.ADMIN_MANUAL' },
        { path: '/superadmin/docs/security-operations', icon: 'security', labelKey: 'DOCS_HUB.SECURITY_OPERATIONS' },
        { path: '/superadmin/docs/troubleshooting', icon: 'build', labelKey: 'DOCS_HUB.TROUBLESHOOTING' },
      ],
    },
  ];
}
