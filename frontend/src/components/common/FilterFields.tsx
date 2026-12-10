import { fieldClass } from './DataTable';
import { labelize } from './labels';

/** A select over a fixed set of API enum values, with an empty "any" option first. */
export function EnumFilter<T extends string>({
  label,
  value,
  anyLabel,
  values,
  onChange,
}: {
  label: string;
  value: T | '';
  anyLabel: string;
  values: readonly T[];
  onChange: (value: string) => void;
}) {
  return (
    <label className="flex min-w-0 max-w-full flex-col gap-1 text-sm font-medium">
      {label}
      <select
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className={fieldClass}
      >
        <option value="">{anyLabel}</option>
        {values.map((option) => (
          <option key={option} value={option}>
            {labelize(option)}
          </option>
        ))}
      </select>
    </label>
  );
}

/** Clears every listed URL filter; disabled while none of them is set. */
export function ResetFiltersButton({
  keys,
  params,
  update,
}: {
  keys: readonly string[];
  params: URLSearchParams;
  update: (changes: Record<string, string>) => void;
}) {
  return (
    <button
      type="button"
      disabled={!keys.some((key) => params.get(key))}
      onClick={() => update(Object.fromEntries(keys.map((key) => [key, ''])))}
      className="whitespace-nowrap rounded-md border border-line bg-surface px-2.5 py-1.5 text-sm font-medium text-ink hover:bg-surface-muted disabled:cursor-not-allowed disabled:opacity-50"
    >
      Reset filters
    </button>
  );
}
