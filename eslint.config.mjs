import js from '@eslint/js'
import globals from 'globals'

export default [
  js.configs.recommended,
  {
    files: ['**/*.mjs'],
    languageOptions: { globals: globals.nodeBuiltin },
    rules: {
      'no-implicit-coercion': 'error',
      'no-var': 'error',
      'no-throw-literal': 'error',
      'no-shadow': 'error',
      'no-return-assign': 'error',
      'no-duplicate-imports': 'error',
      'prefer-const': 'error',
      'prefer-template': 'error',
      eqeqeq: 'error',
      curly: ['error', 'multi-line'],
    },
  },
]
