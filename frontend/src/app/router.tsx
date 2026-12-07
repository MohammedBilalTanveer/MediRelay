import { createBrowserRouter, Navigate, type RouteObject } from 'react-router';

import { AppShell } from '../components/layout/AppShell';
import { LoginPage } from '../features/auth/LoginPage';
import { RequireAuth } from '../features/auth/RequireAuth';
import { FacilitiesPage } from '../features/facilities/FacilitiesPage';
import { FacilityDetailPage } from '../features/facilities/FacilityDetailPage';
import { BatchDetailPage } from '../features/inventory/BatchDetailPage';
import { InventoryPage } from '../features/inventory/InventoryPage';
import { SystemStatusPage } from '../features/system-status/SystemStatusPage';
import { NotFoundPage } from './NotFoundPage';

/** Routes inside the signed-in shell. Feature routes are added per milestone. */
export const appRoutes: RouteObject[] = [
  { index: true, element: <Navigate to="/facilities" replace /> },
  { path: 'facilities', element: <FacilitiesPage /> },
  { path: 'facilities/:facilityId', element: <FacilityDetailPage /> },
  { path: 'inventory', element: <InventoryPage /> },
  { path: 'inventory/batches/:batchId', element: <BatchDetailPage /> },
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
