import { createBrowserRouter, Navigate, type RouteObject } from 'react-router';

import { AppShell } from '../components/layout/AppShell';
import { AnomaliesPage } from '../features/anomalies/AnomaliesPage';
import { BacktestPage } from '../features/backtest/BacktestPage';
import { EquityPage } from '../features/equity/EquityPage';
import { ActivityPage } from '../features/activity/ActivityPage';
import { ExpiryPage } from '../features/expiry/ExpiryPage';
import { FacilitiesPage } from '../features/facilities/FacilitiesPage';
import { FacilityDetailPage } from '../features/facilities/FacilityDetailPage';
import { StockoutDetailPage } from '../features/forecasts/StockoutDetailPage';
import { StockoutForecastsPage } from '../features/forecasts/StockoutForecastsPage';
import { BatchDetailPage } from '../features/inventory/BatchDetailPage';
import { InventoryPage } from '../features/inventory/InventoryPage';
import { DigitalTwinPage } from '../features/digital-twin/DigitalTwinPage';
import { OverviewPage } from '../features/overview/OverviewPage';
import { ProcurementPage } from '../features/procurement/ProcurementPage';
import { ProposalDetailPage } from '../features/procurement/ProposalDetailPage';
import { ProposalsPage } from '../features/procurement/ProposalsPage';
import { RecipientOptionsPage } from '../features/redistribution/RecipientOptionsPage';
import { RedistributionPage } from '../features/redistribution/RedistributionPage';
import { CopilotPage } from '../features/assistant/CopilotPage';
import { CrisisLabPage } from '../features/simulations/CrisisLabPage';
import { ScenarioDetailPage } from '../features/simulations/ScenarioDetailPage';
import { TransferDetailPage } from '../features/transfers/TransferDetailPage';
import { TransfersPage } from '../features/transfers/TransfersPage';
import { SystemStatusPage } from '../features/system-status/SystemStatusPage';
import { NotFoundPage } from './NotFoundPage';

/** Routes inside the app shell (no login: demo mode, synthetic data). */
export const appRoutes: RouteObject[] = [
  { index: true, element: <Navigate to="/overview" replace /> },
  { path: 'overview', element: <OverviewPage /> },
  { path: 'digital-twin', element: <DigitalTwinPage /> },
  { path: 'facilities', element: <FacilitiesPage /> },
  { path: 'facilities/:facilityId', element: <FacilityDetailPage /> },
  { path: 'inventory', element: <InventoryPage /> },
  { path: 'inventory/batches/:batchId', element: <BatchDetailPage /> },
  { path: 'forecasts', element: <StockoutForecastsPage /> },
  { path: 'forecasts/accuracy', element: <BacktestPage /> },
  { path: 'anomalies', element: <AnomaliesPage /> },
  { path: 'equity', element: <EquityPage /> },
  { path: 'forecasts/:facilityId/:medicineId', element: <StockoutDetailPage /> },
  { path: 'expiry', element: <ExpiryPage /> },
  { path: 'redistribution', element: <RedistributionPage /> },
  { path: 'redistribution/batch/:batchId', element: <RecipientOptionsPage /> },
  { path: 'procurement', element: <ProcurementPage /> },
  { path: 'procurement/proposals', element: <ProposalsPage /> },
  { path: 'procurement/proposals/:proposalId', element: <ProposalDetailPage /> },
  { path: 'simulations', element: <CrisisLabPage /> },
  { path: 'simulations/:scenarioId', element: <ScenarioDetailPage /> },
  { path: 'copilot', element: <CopilotPage /> },
  { path: 'transfers', element: <TransfersPage /> },
  { path: 'transfers/:transferId', element: <TransferDetailPage /> },
  { path: 'activity', element: <ActivityPage /> },
  { path: 'system', element: <SystemStatusPage /> },
];

export const routes: RouteObject[] = [
  { path: '/', element: <AppShell />, children: appRoutes },
  { path: '*', element: <NotFoundPage /> },
];

export function createAppRouter() {
  return createBrowserRouter(routes);
}
