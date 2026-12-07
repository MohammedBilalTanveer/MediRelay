import { createBrowserRouter } from 'react-router';

import { SystemStatusPage } from '../features/system-status/SystemStatusPage';
import { NotFoundPage } from './NotFoundPage';

export const routes = [
  { path: '/', element: <SystemStatusPage /> },
  { path: '*', element: <NotFoundPage /> },
];

export function createAppRouter() {
  return createBrowserRouter(routes);
}
