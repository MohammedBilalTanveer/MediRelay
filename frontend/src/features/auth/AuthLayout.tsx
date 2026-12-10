import { type ReactNode } from 'react';

import { BrandMark, BrandPanel } from './AuthBrand';

export function AuthLayout({
  title,
  description,
  eyebrow = 'Secure workspace access',
  children,
}: {
  title: string;
  description: string;
  eyebrow?: string;
  children: ReactNode;
}) {
  return (
    <main className="relative min-h-screen overflow-hidden bg-canvas sm:px-5 sm:py-6 lg:px-8">
      <div aria-hidden="true" className="pointer-events-none absolute inset-0 overflow-hidden">
        <div className="absolute -right-36 -top-40 size-[30rem] rounded-full bg-[#dce9ed]/70 blur-3xl" />
        <div className="absolute -bottom-48 -left-36 size-[28rem] rounded-full bg-[#e1ecea]/70 blur-3xl" />
      </div>
      <div className="relative mx-auto grid min-h-screen w-full max-w-[1320px] overflow-hidden bg-surface shadow-none sm:min-h-[calc(100vh-3rem)] sm:rounded-2xl sm:shadow-[0_24px_70px_-38px_rgba(23,43,58,0.35)] md:grid-cols-[minmax(0,0.95fr)_minmax(440px,1.05fr)] md:rounded-[1.65rem] md:border md:border-white/80">
        <BrandPanel />
        <section
          aria-labelledby="auth-page-title"
          className="flex min-w-0 items-center justify-center px-5 py-8 sm:px-8 sm:py-10 md:px-10 lg:px-14 lg:py-12"
        >
          <div className="w-full max-w-[430px]">
            <div className="mb-8 md:hidden">
              <BrandMark compact />
            </div>
            <div className="mb-7">
              <p className="text-[0.67rem] font-semibold tracking-[0.17em] text-secondary-ink uppercase">
                {eyebrow}
              </p>
              <h1
                id="auth-page-title"
                className="mt-2.5 text-[1.9rem] leading-tight font-semibold tracking-[-0.035em] text-ink sm:text-[2.1rem]"
              >
                {title}
              </h1>
              <p className="mt-2 max-w-md text-sm leading-6 text-ink-muted">{description}</p>
            </div>
            {children}
            <p className="mt-8 text-center text-xs leading-5 text-ink-muted">
              MediRelay Sentinel <span aria-hidden="true">·</span> Supply continuity, made clearer
            </p>
          </div>
        </section>
      </div>
    </main>
  );
}
