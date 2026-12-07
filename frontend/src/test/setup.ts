import '@testing-library/jest-dom/vitest';
import { cleanup, configure } from '@testing-library/react';
import { afterEach } from 'vitest';

// Slow CI/OneDrive disks make the 1s default flaky for lazily imported chart bundles.
configure({ asyncUtilTimeout: 5000 });

afterEach(() => {
  cleanup();
});
