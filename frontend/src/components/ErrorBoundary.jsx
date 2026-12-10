import React from 'react';

/** Keeps a render failure inside one page from blanking the entire workspace. */
export class ErrorBoundary extends React.Component {
  state = { hasError: false };

  static getDerivedStateFromError() {
    return { hasError: true };
  }

  componentDidCatch(error, info) {
    // Keep diagnostics local to the browser console; never render stack traces to users.
    if (import.meta.env.DEV) {
      console.error('STOCKWISE AI page render failed.', error, info?.componentStack);
    }
  }

  render() {
    if (this.state.hasError) {
      return (
        <section className="panel mx-auto max-w-2xl p-6" role="alert" aria-live="assertive">
          <h2 className="text-base font-semibold text-slate-900 dark:text-white">This page could not be displayed</h2>
          <p className="mt-2 text-sm text-slate-600 dark:text-slate-300">
            The rest of STOCKWISE AI is still available. Reload this page to try again.
          </p>
          <button
            type="button"
            onClick={() => window.location.reload()}
            className="mt-4 rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-emerald-600 dark:bg-emerald-600 dark:hover:bg-emerald-500"
          >
            Reload page
          </button>
        </section>
      );
    }

    return this.props.children;
  }
}
