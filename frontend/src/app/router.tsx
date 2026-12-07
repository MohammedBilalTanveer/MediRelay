import { createBrowserRouter, Navigate, type RouteObject } from 'react-router';

import { AppShell } from '../components/layout/AppShell';
import { LoginPage } from '../features/auth/LoginPage';
import { RequireAuth } from '../features/auth/RequireAuth';
import { SystemStatusPage } from '../features/system-status/SystemStatusPage';
import { NotFoundPage } from './NotFoundPage';

/** Routes inside the signed-in shell. Feature routes are added per milestone. */
export const appRoutes: RouteObject[] = [
  { index: true, element: <Navigate to="/facilities" replace /> },
  { path: 'system', element: <SystemStatusPage /> },
];

export const routes: RouteObject[] = [
  { path: '/login', element: <LoginPage /> },
  {
    path: '/',
    element: (
      <RequireAuth>
        <AppShell />
      </RequireAuth>
    ),
    children: appRoutes,
  },
  { path: '*', element: <NotFoundPage /> },
];

export function createAppRouter() {
  return createBrowserRouter(routes);
}
