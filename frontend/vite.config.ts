import { readFileSync } from 'node:fs';

import tailwindcss from '@tailwindcss/vite';
import react from '@vitejs/plugin-react';
import { defineConfig } from 'vitest/config';

// 127.0.0.1 (not "localhost"): Node resolves localhost to ::1 first, but uvicorn binds IPv4.
const API_TARGET = process.env.MEDIRELAY_API_TARGET ?? 'http://127.0.0.1:8000';
const API_PROXY = { '/api': API_TARGET, '/health': API_TARGET };

interface VercelConfig {
  headers?: { source: string; headers: { key: string; value: string }[] }[];
}

/**
 * The production response headers from vercel.json, including the enforced CSP (D-077). The dev
 * server cannot use them (Vite injects inline scripts for hot reload), so only `vite preview`,
 * which serves the built bundle, applies them. Playwright runs against the preview build.
 */
function productionHeaders(): Record<string, string> {
  const config = JSON.parse(
    readFileSync(new URL('./vercel.json', import.meta.url), 'utf8'),
  ) as VercelConfig;
  const rule = config.headers?.find((item) => item.source === '/(.*)');
  return Object.fromEntries((rule?.headers ?? []).map(({ key, value }) => [key, value]));
}

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    strictPort: true,
    proxy: API_PROXY,
  },
  preview: {
    port: 5173,
    strictPort: true,
    proxy: API_PROXY,
    headers: productionHeaders(),
  },
  test: {
    environment: 'jsdom',
    include: ['src/**/*.test.{ts,tsx}'],
    setupFiles: ['./src/test/setup.ts'],
    css: false,
    restoreMocks: true,
    unstubGlobals: true,
    coverage: {
      provider: 'v8',
      include: ['src/**/*.{ts,tsx}'],
      exclude: [
        'src/**/*.test.{ts,tsx}',
        'src/test/**',
        'src/main.tsx',
        // WebGL rendering components need a GPU context that jsdom does not provide; they are
        // exercised by the Digital Twin E2E checks. The scene's pure planning and geometry
        // modules stay measured.
        'src/features/digital-twin/scene/{TwinScene,assets,buildings,nature,roads,site}.tsx',
        'src/features/digital-twin/scene/{textures,context}.ts',
      ],
      reporter: ['text-summary', 'json-summary'],
      // Ratchet (D-082): just under the measured level; raise as coverage grows.
      thresholds: { statements: 85, branches: 78, functions: 80, lines: 86 },
    },
  },
});
