import type { BatchStatus, StockoutRiskLevel } from '../../types/api';
import { labelize } from './labels';
import { StatusBadge, type StatusTone } from './StatusBadge';

const riskTone: Record<StockoutRiskLevel, StatusTone> = {
  critical: 'critical',
  high: 'warning',
  medium: 'info',
  low: 'success',
  unknown: 'neutral',
};

const batchTone: Record<BatchStatus, StatusTone> = {
  available: 'success',
  quarantined: 'warning',
  recalled: 'critical',
  damaged: 'critical',
  blocked: 'warning',
};

export function RiskBadge({ level }: { level: StockoutRiskLevel }) {
  return <StatusBadge tone={riskTone[level]} label={labelize(level)} />;
}

export function BatchStatusBadge({ status }: { status: BatchStatus }) {
  return <StatusBadge tone={batchTone[status]} label={labelize(status)} />;
}
