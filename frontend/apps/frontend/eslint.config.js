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

// Cross-feature import DEBT (burn-down list): components used across features
// while still living inside one. Each entry is an explicit exception to the
// boundary rule. To burn one down: move the component to src/app/shared/,
// update importers to @app/shared/..., delete the line here.
// 2026-07-20: list cleared — all 11 components (plus their closure) now live
// under src/app/shared/components/. Keep the mechanism for future exceptions.
const CROSS_FEATURE_DEBT = [];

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
      // Ratchet COMPLETE (2026-07-20): every rule below is back at "error" —
      // the warn-level debt (176 warnings at its peak) is fully burned down.
      // New code fails the lint gate immediately instead of accruing debt.
      "@typescript-eslint/no-explicit-any": "error",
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
      "@angular-eslint/no-output-native": "error",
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
    // Ratchet COMPLETE (2026-07-20) — template rules all back at "error".
    // eqeqeq: null checks use the `!= null` idiom on purpose (covers undefined).
    rules: {
      "@angular-eslint/template/prefer-control-flow": "error",
      "@angular-eslint/template/eqeqeq": ["error", { allowNullOrUndefined: true }],
      "@angular-eslint/template/label-has-associated-control": "error",
      "@angular-eslint/template/interactive-supports-focus": "error",
      "@angular-eslint/template/click-events-have-key-events": "error",
      "@angular-eslint/template/elements-content": "error",
      "@angular-eslint/template/alt-text": "error",
    },
  }
]);
