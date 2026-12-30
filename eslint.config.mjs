import js from '@eslint/js';
import globals from 'globals';

const message = 'Text reaches the page as text nodes only.';

export default [
  { ignores: ['node_modules/**', '.venv*/**', 'test-results/**'] },
  js.configs.recommended,
  {
    files: ['**/*.js', '**/*.mjs'],
    languageOptions: { ecmaVersion: 2022, sourceType: 'module', globals: { ...globals.browser } },
    rules: {
      'max-lines': ['error', { max: 600 }],
      'no-eval': 'error',
      'no-implied-eval': 'error',
      'no-new-func': 'error',
      'no-restricted-syntax': [
        'error',
        { selector: 'AssignmentExpression[left.property.name=/^(innerHTML|outerHTML)$/]', message },
        { selector: "CallExpression[callee.property.name='insertAdjacentHTML']", message },
      ],
      'no-unused-vars': ['error', { argsIgnorePattern: '^_' }],
    },
  },
  {
    files: ['tests/js/**/*.mjs'],
    languageOptions: { globals: { ...globals.node } },
    rules: { 'max-lines': ['error', { max: 800 }] },
  },
];
