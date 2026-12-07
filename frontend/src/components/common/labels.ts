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
