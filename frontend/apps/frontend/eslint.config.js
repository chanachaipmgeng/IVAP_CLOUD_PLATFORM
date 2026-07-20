// @ts-check
const fs = require("node:fs");
const path = require("node:path");
const eslint = require("@eslint/js");
const { defineConfig } = require("eslint/config");
const tseslint = require("typescript-eslint");
const angular = require("angular-eslint");

// Feature folders under src/app/features — used to generate per-feature module
// boundary rules (a feature may import from itself via @app/features/<self>,
// never from a sibling feature).
const FEATURES = fs
  .readdirSync(path.join(__dirname, "src/app/features"), { withFileTypes: true })
  .filter((d) => d.isDirectory())
  .map((d) => d.name);

// Cross-feature import DEBT (burn-down list): components that are used across
// features today but still live inside a feature. Each entry is an explicit
// exception to the boundary rule. To burn one down: move the component to
// src/app/shared/, update importers to @app/shared/..., delete the line here.
const CROSS_FEATURE_DEBT = [
  "!@app/features/auth/auth-field.component",
  "!@app/features/cameras/camera-dialog.component",
  "!@app/features/cameras/camera-preview-dialog.component",
  "!@app/features/cameras/inline-browser-webcam-push.component",
  "!@app/features/company/company-profile-panel.component",
  "!@app/features/events/event-detail-dialog.component",
  "!@app/features/events/event-detail-from-live",
  "!@app/features/settings/settings-section-header.component",
  // Nested path needs its intermediate directory re-included first
  // (gitignore rule: a file can't be re-included under an excluded dir).
  "!@app/features/superadmin/global-models",
  "!@app/features/superadmin/global-models/ai-model-dialog.component",
  "!@app/features/users/user-detail-drawer.component",
  "!@app/features/video-wall/wall-slot-player.component",
];

module.exports = defineConfig([
  {
    files: ["**/*.ts"],
    extends: [
      eslint.configs.recommended,
      tseslint.configs.recommended,
      tseslint.configs.stylistic,
      angular.configs.tsRecommended,
    ],
    processor: angular.processInlineTemplates,
    rules: {
      "@angular-eslint/directive-selector": [
        "error",
        {
          type: "attribute",
          // "ivap" is the design-system prefix (e.g. mat-form-field[ivapField]).
          prefix: ["app", "ivap"],
          style: "camelCase",
        },
      ],
      "@angular-eslint/component-selector": [
        "error",
        {
          type: "element",
          prefix: "app",
          style: "kebab-case",
        },
      ],
      // Ratchet: pre-existing debt downgraded to warn so the gate can be made
      // blocking now (errors = 0) while these burn down over time. Re-promote to
      // "error" per rule as each backlog is cleared.
      // Burned down + promoted 2026-07-20: no-unused-vars, no-empty-function,
      // no-empty-lifecycle-method, prefer-inject.
      "@typescript-eslint/no-explicit-any": "warn",
      "@typescript-eslint/no-unused-vars": [
        "error",
        {
          // `_`-prefix marks intentionally unused (destructured drops, tracked
          // signal reads, ignored callback args).
          argsIgnorePattern: "^_",
          varsIgnorePattern: "^_",
          caughtErrorsIgnorePattern: "^_",
        },
      ],
      // Intentional swallows are written `() => undefined`, never `() => {}`.
      "@typescript-eslint/no-empty-function": "error",
      "@angular-eslint/no-empty-lifecycle-method": "error",
      "@angular-eslint/no-output-native": "warn",
      "@angular-eslint/prefer-inject": "error",
    },
  },
  // Per-feature module boundaries: a feature may import itself via its own
  // @app/features/<self> alias; sibling features are off-limits except for the
  // CROSS_FEATURE_DEBT burn-down list above. Parent-relative paths are banned
  // outright — use the alias form so the boundary stays checkable.
  ...FEATURES.map((feature) => ({
    files: [`src/app/features/${feature}/**/*.ts`],
    rules: {
      "@typescript-eslint/no-restricted-imports": [
        "error",
        {
          patterns: [
            {
              // gitignore semantics: exclude at FILE level (`*/**`), never the
              // feature directory itself — excluding a directory would make the
              // per-file debt negations below unable to re-include anything.
              group: [
                "@app/features/*/**",
                `!@app/features/${feature}/**`,
                ...CROSS_FEATURE_DEBT,
              ],
              message: "Module Boundary Violation: Do not import directly from other features. Use @app/core or @app/shared instead (or move the component to shared and drop it from CROSS_FEATURE_DEBT).",
            },
            {
              group: ["../*"],
              message: "Module Boundary Violation: Avoid parent-relative imports. Use @app/core/, @app/shared/ or your own @app/features/" + feature + "/ alias instead.",
            }
          ]
        }
      ]
    }
  })),
  {
    files: ["**/*.html"],
    extends: [
      angular.configs.templateRecommended,
      angular.configs.templateAccessibility,
    ],
    // Ratchet (see above): template a11y debt as warn.
    // Burned down + promoted 2026-07-20: prefer-control-flow, eqeqeq
    // (null checks use the `!= null` idiom on purpose — covers undefined too).
    rules: {
      "@angular-eslint/template/prefer-control-flow": "error",
      "@angular-eslint/template/eqeqeq": ["error", { allowNullOrUndefined: true }],
      "@angular-eslint/template/label-has-associated-control": "warn",
      "@angular-eslint/template/interactive-supports-focus": "warn",
      "@angular-eslint/template/click-events-have-key-events": "warn",
      "@angular-eslint/template/elements-content": "warn",
      "@angular-eslint/template/alt-text": "warn",
    },
  }
]);
