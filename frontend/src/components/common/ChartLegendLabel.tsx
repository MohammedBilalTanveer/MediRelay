/**
 * Legend text for Recharts charts. Recharts colours legend text with its series colour, which
 * falls below 4.5:1 on white for some series; the swatch keeps the series colour and the text
 * uses the body ink instead (WCAG 1.4.3).
 */
export function ChartLegendLabel({ value }: { value: unknown }) {
  return <span className="text-ink">{String(value)}</span>;
}
