import js from '@eslint/js';
import pluginVue from 'eslint-plugin-vue';
import globals from 'globals';

export default [
    { ignores: ['dist/**', 'node_modules/**'] },
    js.configs.recommended,
    ...pluginVue.configs['flat/essential'],
    {
        languageOptions: {
            ecmaVersion: 'latest',
            sourceType: 'module',
            globals: { ...globals.browser, ...globals.node, __APP_VERSION__: 'readonly', __APP_DATE__: 'readonly' }
        },
        rules: {
            'vue/multi-word-component-names': 'off',
            'no-unused-vars': ['error', { args: 'none', caughtErrors: 'none' }]
        }
    }
];
