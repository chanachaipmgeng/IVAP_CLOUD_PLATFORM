// @ts-check
const eslint = require("@eslint/js");
const { defineConfig } = require("eslint/config");
const tseslint = require("typescript-eslint");
const angular = require("angular-eslint");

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
      "@typescript-eslint/no-explicit-any": "warn",
      "@typescript-eslint/no-unused-vars": "warn",
      "@typescript-eslint/no-empty-function": "warn",
      "@angular-eslint/no-empty-lifecycle-method": "warn",
      "@angular-eslint/no-output-native": "warn",
      "@angular-eslint/prefer-inject": "warn",
    },
  },
  {
    files: ["src/app/features/**/*.ts"],
    rules: {
      "@typescript-eslint/no-restricted-imports": [
        "error",
        {
          patterns: [
            {
              group: ["@app/features/*"],
              message: "Module Boundary Violation: Do not import directly from other features. Use @app/core or @app/shared instead.",
            },
            {
              group: ["../*"],
              message: "Module Boundary Violation: Avoid relative paths navigating outside the current feature. Use absolute paths like @app/core/ or @app/shared/ instead.",
            }
          ]
        }
      ]
    }
  },
  {
    files: ["**/*.html"],
    extends: [
      angular.configs.templateRecommended,
      angular.configs.templateAccessibility,
    ],
    // Ratchet (see above): template stylistic/a11y/control-flow debt as warn.
    rules: {
      "@angular-eslint/template/prefer-control-flow": "warn",
      "@angular-eslint/template/eqeqeq": "warn",
      "@angular-eslint/template/label-has-associated-control": "warn",
      "@angular-eslint/template/interactive-supports-focus": "warn",
      "@angular-eslint/template/click-events-have-key-events": "warn",
      "@angular-eslint/template/elements-content": "warn",
      "@angular-eslint/template/alt-text": "warn",
    },
  }
]);
