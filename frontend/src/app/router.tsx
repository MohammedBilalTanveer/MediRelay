import type { ComponentType } from 'react';
import { createBrowserRouter, Navigate, type RouteObject } from 'react-router';

import { LoadingState } from '../components/common/QueryState';
import { AppShell } from '../components/layout/AppShell';
import { OverviewPage } from '../features/overview/OverviewPage';
import { NotFoundPage } from './NotFoundPage';
import { RouteErrorPage } from './RouteErrorPage';

/**
 * Route-level code splitting: every page except the landing Overview is loaded on demand,
 * so the first paint does not download charts, tables and the 3D twin for every screen.
 * The router resolves `lazy` before rendering, so pages never flash an empty shell.
 */
type PageModule = Record<string, unknown>;

function page<M extends PageModule>(load: () => Promise<M>, name: keyof M & string) {
  return async () => {
    const module = await load();
    return { Component: module[name] as ComponentType };
  };
}

/** Routes inside the app shell (no login: demo mode, synthetic data). */
export const appRoutes: RouteObject[] = [
  { index: true, element: <Navigate to="/overview" replace /> },
  { path: 'overview', element: <OverviewPage /> },
  {
    path: 'digital-twin',
    lazy: page(() => import('../features/digital-twin/DigitalTwinPage'), 'DigitalTwinPage'),
  },
  {
    path: 'facilities',
    lazy: page(() => import('../features/facilities/FacilitiesPage'), 'FacilitiesPage'),
  },
  {
    path: 'facilities/:facilityId',
    lazy: page(() => import('../features/facilities/FacilityDetailPage'), 'FacilityDetailPage'),
  },
  {
    path: 'inventory',
    lazy: page(() => import('../features/inventory/InventoryPage'), 'InventoryPage'),
  },
  {
    path: 'inventory/batches/:batchId',
    lazy: page(() => import('../features/inventory/BatchDetailPage'), 'BatchDetailPage'),
  },
  {
    path: 'forecasts',
    lazy: page(
      () => import('../features/forecasts/StockoutForecastsPage'),
      'StockoutForecastsPage',
    ),
  },
  {
    path: 'forecasts/accuracy',
    lazy: page(() => import('../features/backtest/BacktestPage'), 'BacktestPage'),
  },
  {
    path: 'anomalies',
    lazy: page(() => import('../features/anomalies/AnomaliesPage'), 'AnomaliesPage'),
  },
  { path: 'equity', lazy: page(() => import('../features/equity/EquityPage'), 'EquityPage') },
  {
    path: 'forecasts/:facilityId/:medicineId',
    lazy: page(() => import('../features/forecasts/StockoutDetailPage'), 'StockoutDetailPage'),
  },
  { path: 'expiry', lazy: page(() => import('../features/expiry/ExpiryPage'), 'ExpiryPage') },
  {
    path: 'redistribution',
    lazy: page(() => import('../features/redistribution/RedistributionPage'), 'RedistributionPage'),
  },
  {
    path: 'redistribution/batch/:batchId',
    lazy: page(
      () => import('../features/redistribution/RecipientOptionsPage'),
      'RecipientOptionsPage',
    ),
  },
  {
    path: 'procurement',
    lazy: page(() => import('../features/procurement/ProcurementPage'), 'ProcurementPage'),
  },
  {
    path: 'procurement/proposals',
    lazy: page(() => import('../features/procurement/ProposalsPage'), 'ProposalsPage'),
  },
  {
    path: 'procurement/proposals/:proposalId',
    lazy: page(() => import('../features/procurement/ProposalDetailPage'), 'ProposalDetailPage'),
  },
  {
    path: 'simulations',
    lazy: page(() => import('../features/simulations/CrisisLabPage'), 'CrisisLabPage'),
  },
  {
    path: 'simulations/:scenarioId',
    lazy: page(() => import('../features/simulations/ScenarioDetailPage'), 'ScenarioDetailPage'),
  },
  { path: 'copilot', lazy: page(() => import('../features/assistant/CopilotPage'), 'CopilotPage') },
  {
    path: 'transfers',
    lazy: page(() => import('../features/transfers/TransfersPage'), 'TransfersPage'),
  },
  {
    path: 'transfers/:transferId',
    lazy: page(() => import('../features/transfers/TransferDetailPage'), 'TransferDetailPage'),
  },
  {
    path: 'activity',
    lazy: page(() => import('../features/activity/ActivityPage'), 'ActivityPage'),
  },
  {
    path: 'system',
    lazy: page(() => import('../features/system-status/SystemStatusPage'), 'SystemStatusPage'),
  },
];

export const routes: RouteObject[] = [
  {
    path: '/',
    element: <AppShell />,
    hydrateFallbackElement: <LoadingState label="Loading MediRelay Sentinel…" />,
    // Pathless layout route: a page error renders inside the shell, keeping navigation usable.
    children: [{ errorElement: <RouteErrorPage />, children: appRoutes }],
  },
  { path: '*', element: <NotFoundPage /> },
];

export function createAppRouter() {
  return createBrowserRouter(routes);
}
