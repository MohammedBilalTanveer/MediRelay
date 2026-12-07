import type {
  BatchStatus,
  DataQualityStatus,
  ExpiryRiskLevel,
  StockoutRiskLevel,
} from '../../types/api';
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

const expiryTone: Record<ExpiryRiskLevel, StatusTone> = {
  high: 'critical',
  medium: 'warning',
  low: 'success',
};

const qualityTone: Record<DataQualityStatus, StatusTone> = {
  sufficient: 'success',
  limited: 'warning',
  insufficient: 'critical',
};

/** Expiry risk level; a null level (not assessable) is shown as the assessment status. */
export function ExpiryRiskBadge({
  level,
  status,
}: {
  level: ExpiryRiskLevel | null;
  status?: string;
}) {
  if (level === null)
    return <StatusBadge tone="neutral" label={labelize(status ?? 'not assessed')} />;
  return <StatusBadge tone={expiryTone[level]} label={`${labelize(level)} risk`} />;
}

export function DataQualityBadge({ status }: { status: DataQualityStatus }) {
  return <StatusBadge tone={qualityTone[status]} label={labelize(status)} />;
}

export function BatchStatusBadge({ status }: { status: BatchStatus }) {
  return <StatusBadge tone={batchTone[status]} label={labelize(status)} />;
}
