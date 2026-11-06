# Frontend

This project was generated using [Angular CLI](https://github.com/angular/angular-cli) version 21.0.2.

## Development server

To start a local development server, run:

```bash
ng serve
```

Once the server is running, open your browser and navigate to `http://localhost:4200/`. The application will automatically reload whenever you modify any of the source files.

## Code scaffolding

Angular CLI includes powerful code scaffolding tools. To generate a new component, run:

```bash
ng generate component component-name
```

For a complete list of available schematics (such as `components`, `directives`, or `pipes`), run:

```bash
ng generate --help
```

## Building

To build the project run:

```bash
ng build
```

This will compile your project and store the build artifacts in the `dist/` directory. By default, the production build optimizes your application for performance and speed.

## Running unit tests

To execute unit tests with the [Vitest](https://vitest.dev/) test runner, use the following command:

```bash
ng test
```

## Running end-to-end tests

For end-to-end (e2e) testing, run:

```bash
ng e2e
```

Angular CLI does not come with an end-to-end testing framework by default. You can choose one that suits your needs.

## Additional Resources

For more information on using the Angular CLI, including detailed command references, visit the [Angular CLI Overview and Command Reference](https://angular.dev/tools/cli) page.

## This repository (AI VISION / IVAP)

Domain-specific routes (Playback, Events deep-links, `resolveApiMediaUrl` for `/clips`), proxy setup (`proxy.conf.json` — `/api` รวม WS, `/snapshots`, `/clips`, `/playground`), and full API tables live in the **[repository README](../../README.md)** at the repo root and in **`docs/อ้างอิง-หน้า-Frontend-และโครงสร้าง.md`** (Thai).

**Sync กับโค้ดล่าสุด:** ดู **[docs/สถานะงานที่เหลือ.md](../../docs/สถานะงานที่เหลือ.md)** (งานค้าง go-live) และ **`.cursor/rules/angular-frontend.mdc`** — สรุปสำคัญ: **`Html5VideoSurfaceComponent`** + **hls.js** สำหรับ `.m3u8` (`hlsMode` / `MediaPlayerComponent.html5HlsMode`); การ์ดกล้อง **http(s)/HLS** เล่นพร้อมกัน; **Video wall** — `WallSlotPlayerComponent` + browser **`chromeless`**; pipeline **per-slot health** / heartbeat Redis
