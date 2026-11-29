// `type-rename-move/<module>` resolves to trmv's sources, as la's tsconfig maps it, so tests need no trmv build.
// Integration tests (`*.integration.test.ts`) run only with LA_INTEGRATION=1 (`npm run test:integration`).
import { fileURLToPath } from 'node:url';
import { configDefaults, defineConfig } from 'vitest/config';

const TRMV_SRC = fileURLToPath(new URL('../trmv/src', import.meta.url));

export default defineConfig({
  resolve: { alias: [{ find: /^type-rename-move\/(.*)$/, replacement: `${TRMV_SRC}/$1/index.ts` }] },
  test: {
    exclude: [...configDefaults.exclude, ...(process.env.LA_INTEGRATION === '1' ? [] : ['**/*.integration.test.ts'])],
  },
});
