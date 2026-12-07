import { Link } from 'react-router';

export function NotFoundPage() {
  return (
    <main id="main" className="mx-auto max-w-xl px-6 py-16">
      <h1 className="text-2xl font-semibold">Page not found</h1>
      <p className="mt-2 text-sm text-ink-muted">This page does not exist in MediRelay Sentinel.</p>
      <Link to="/" className="mt-4 inline-block font-medium text-primary-ink underline">
        Go to the home page
      </Link>
    </main>
  );
}
