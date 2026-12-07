import { createBrowserRouter, Navigate, type RouteObject } from 'react-router';

import { AppShell } from '../components/layout/AppShell';
import { ExpiryPage } from '../features/expiry/ExpiryPage';
import { FacilitiesPage } from '../features/facilities/FacilitiesPage';
import { FacilityDetailPage } from '../features/facilities/FacilityDetailPage';
import { StockoutDetailPage } from '../features/forecasts/StockoutDetailPage';
import { StockoutForecastsPage } from '../features/forecasts/StockoutForecastsPage';
import { BatchDetailPage } from '../features/inventory/BatchDetailPage';
import { InventoryPage } from '../features/inventory/InventoryPage';
import { OverviewPage } from '../features/overview/OverviewPage';
import { ProcurementPage } from '../features/procurement/ProcurementPage';
import { RecipientOptionsPage } from '../features/redistribution/RecipientOptionsPage';
import { RedistributionPage } from '../features/redistribution/RedistributionPage';
import { SystemStatusPage } from '../features/system-status/SystemStatusPage';
import { NotFoundPage } from './NotFoundPage';

/** Routes inside the app shell (no login: demo mode, synthetic data). */
export const appRoutes: RouteObject[] = [
  { index: true, element: <Navigate to="/overview" replace /> },
  { path: 'overview', element: <OverviewPage /> },
  { path: 'facilities', element: <FacilitiesPage /> },
  { path: 'facilities/:facilityId', element: <FacilityDetailPage /> },
  { path: 'inventory', element: <InventoryPage /> },
  { path: 'inventory/batches/:batchId', element: <BatchDetailPage /> },
  { path: 'forecasts', element: <StockoutForecastsPage /> },
  { path: 'forecasts/:facilityId/:medicineId', element: <StockoutDetailPage /> },
  { path: 'expiry', element: <ExpiryPage /> },
  { path: 'redistribution', element: <RedistributionPage /> },
  { path: 'redistribution/batch/:batchId', element: <RecipientOptionsPage /> },
  { path: 'procurement', element: <ProcurementPage /> },
  { path: 'system', element: <SystemStatusPage /> },
];

export const routes: RouteObject[] = [
  { path: '/', element: <AppShell />, children: appRoutes },
  { path: '*', element: <NotFoundPage /> },
];

export function createAppRouter() {
  return createBrowserRouter(routes);
}
