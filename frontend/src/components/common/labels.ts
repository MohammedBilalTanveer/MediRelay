import { ApiError } from '../../lib/api/client';

/** "cold_chain" -> "Cold chain". */
export function labelize(value: string): string {
  const text = value.replace(/_/g, ' ');
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return 'Unexpected error while contacting the API.';
}

/**
 * Display name of a medicine. Catalogue names usually already contain the strength
 * ("Amoxicillin 500 mg capsule"), so the strength is appended only when it is missing.
 */
export function medicineLabel(medicine: { name: string; strength: string }): string {
  const strength = medicine.strength.trim();
  if (!strength || medicine.name.toLowerCase().includes(strength.toLowerCase())) {
    return medicine.name;
  }
  return `${medicine.name} ${strength}`;
}
