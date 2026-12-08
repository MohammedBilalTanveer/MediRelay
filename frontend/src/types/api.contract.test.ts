/// <reference types="node" />
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';

import { describe, expect, it } from 'vitest';

import openApiDocument from '../generated/openapi.json';
import type {
  AnalyticsMeta,
  BatchDetail,
  BatchRow,
  DashboardSummary,
  FacilityDetail,
  FacilityInventorySummary,
  FacilityRef,
  FacilitySummary,
  HealthResponse,
  MetaResponse,
  Medicine,
  MedicineRef,
  Page,
  ProcurementProposal,
  ProcurementProposalCreate,
  ProcurementRecommendation,
  RedistributionOptions,
  Reservation,
  RiskCounts,
  StockoutForecastDetail,
  StockoutRiskRow,
  TransferCreateRequest,
  TransferDetail,
  TransferSummary,
} from './api';
import { CONTRACT_ENUMS } from './api';

// Vitest runs with the frontend/ folder as cwd; jsdom gives import.meta.url a non-file scheme.
const domainRules = readFileSync(resolve(process.cwd(), '../docs/DOMAIN_RULES.md'), 'utf-8');

function documentedEnums(): Map<string, string[]> {
  const section = domainRules.split('## 1. Canonical enums')[1]?.split('## 2.')[0] ?? '';
  const result = new Map<string, string[]>();
  for (const line of section.split('\n')) {
    const match = /^\|\s*`([a-z_]+)`\s*\|(.+)\|\s*$/.exec(line);
    if (match?.[1] && match[2]) {
      result.set(
        match[1],
        [...match[2].matchAll(/`([^`]+)`/g)].map((m) => m[1] ?? ''),
      );
    }
  }
  return result;
}

type ApiSchemas = typeof openApiDocument.components.schemas;
type SchemaName = keyof ApiSchemas;
type SchemaProperties<Name extends SchemaName> = ApiSchemas[Name] extends {
  properties: infer Properties;
}
  ? keyof Properties
  : never;
type HasSameKeys<Type extends object, Name extends SchemaName> = [keyof Type] extends [
  SchemaProperties<Name>,
]
  ? [SchemaProperties<Name>] extends [keyof Type]
    ? true
    : false
  : false;
type Assert<T extends true> = T;

// This is intentionally a key-level drift guard; Ajv validates full response values at runtime.
export type ApiSchemaShapeChecks = [
  Assert<HasSameKeys<HealthResponse, 'HealthResponse'>>,
  Assert<HasSameKeys<MetaResponse, 'MetaResponse'>>,
  Assert<HasSameKeys<FacilityRef, 'FacilityRef'>>,
  Assert<HasSameKeys<MedicineRef, 'MedicineRef'>>,
  Assert<HasSameKeys<RiskCounts, 'RiskCounts'>>,
  Assert<HasSameKeys<FacilitySummary, 'FacilitySummary'>>,
  Assert<HasSameKeys<FacilityDetail, 'FacilityDetail'>>,
  Assert<HasSameKeys<FacilityInventorySummary, 'FacilityInventorySummary'>>,
  Assert<HasSameKeys<Medicine, 'Medicine'>>,
  Assert<HasSameKeys<BatchRow, 'BatchRow'>>,
  Assert<HasSameKeys<BatchDetail, 'BatchDetail'>>,
  Assert<HasSameKeys<Reservation, 'Reservation'>>,
  Assert<HasSameKeys<AnalyticsMeta, 'AnalyticsMeta'>>,
  Assert<HasSameKeys<StockoutRiskRow, 'StockoutRiskRow'>>,
  Assert<HasSameKeys<StockoutForecastDetail, 'StockoutForecastDetail'>>,
  Assert<HasSameKeys<DashboardSummary, 'DashboardSummary'>>,
  Assert<HasSameKeys<RedistributionOptions, 'RedistributionOptions'>>,
  Assert<HasSameKeys<ProcurementRecommendation, 'ProcurementRecommendationOut'>>,
  Assert<HasSameKeys<ProcurementProposal, 'ProcurementProposalOut'>>,
  Assert<HasSameKeys<TransferSummary, 'TransferSummary'>>,
  Assert<HasSameKeys<TransferDetail, 'TransferDetail'>>,
  Assert<HasSameKeys<TransferCreateRequest, 'TransferCreate'>>,
  Assert<HasSameKeys<ProcurementProposalCreate, 'ProcurementCreate'>>,
  Assert<HasSameKeys<Page<FacilitySummary>, 'Page_FacilitySummary_'>>,
];

describe('frontend enum mirror (contract-drift guard)', () => {
  const documented = documentedEnums();

  it('covers every enum in DOMAIN_RULES.md §1', () => {
    expect([...documented.keys()].sort()).toEqual(Object.keys(CONTRACT_ENUMS).sort());
  });

  it.each([...documented.entries()])('%s values match the domain rules', (name, values) => {
    expect([...(CONTRACT_ENUMS[name] ?? [])].sort()).toEqual([...values].sort());
  });
});
