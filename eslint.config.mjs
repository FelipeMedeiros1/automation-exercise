import js from '@eslint/js';
import globals from 'globals';

export default [
  {
    ignores: ['node_modules/**', '.tools/**', 'performance/api/**', 'performance/results/**', 'cypress/reports/**', 'cypress/screenshots/**',
      'cypress/videos/**', 'cypress/downloads/**'],
  },
  js.configs.recommended,
  {
    files: ['performance/test/k6/**/*.js'],
    languageOptions: { globals: { __ENV: 'readonly', open: 'readonly', console: 'readonly' } },
  },
  {
    files: ['cypress/**/*.js'],
    languageOptions: {
      globals: {
        ...globals.browser,
        ...globals.mocha,
        cy: 'readonly',
        Cypress: 'readonly',
        expect: 'readonly',
      },
    },
  },
  {
    files: ['*.js', '*.mjs', 'scripts/**/*.cjs', 'performance/scripts/**/*.cjs'],
    languageOptions: { globals: globals.node },
  },
];
