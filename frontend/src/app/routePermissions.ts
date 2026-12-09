const ROUTE_PERMISSIONS: ReadonlyArray<readonly [string, string]> = [
  ['/overview', 'dashboard.read_network'],
  ['/facilities', 'facility.read'],
  ['/inventory', 'inventory.read'],
  ['/forecasts', 'forecast.read'],
  ['/anomalies', 'forecast.read'],
  ['/expiry', 'expiry.read'],
  ['/equity', 'dashboard.read_network'],
  ['/redistribution', 'redistribution.recommend'],
  ['/procurement', 'procurement.recommendation.read'],
  ['/transfers', 'transfer.proposal.read'],
  ['/digital-twin', 'dashboard.read_network'],
  ['/simulations', 'simulation.read'],
  ['/copilot', 'dashboard.read_network'],
  ['/activity', 'audit.read'],
  ['/users', 'user.read'],
  ['/system', 'dashboard.read_network'],
];

export function permissionForPath(pathname: string): string | undefined {
  const route = [...ROUTE_PERMISSIONS]
    .sort(([left], [right]) => right.length - left.length)
    .find(([path]) => pathname === path || pathname.startsWith(`${path}/`));
  return route?.[1];
}
