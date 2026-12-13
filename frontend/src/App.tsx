import React from 'react';
import { BrowserRouter } from 'react-router-dom';
import { AppProviders } from './app/providers';
import { AppRouter } from './app/router';

interface ErrorBoundaryState {
  error: Error | null;
}

class RootErrorBoundary extends React.Component<
  { children: React.ReactNode },
  ErrorBoundaryState
> {
  state: ErrorBoundaryState = { error: null };

  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return { error };
  }

  render(): React.ReactNode {
    if (this.state.error) {
      return (
        <div className="min-h-screen bg-[#E4E8E3] text-[#111613] flex items-center justify-center p-6">
          <div className="max-w-lg w-full rounded-2xl border border-[#D5DDD3] bg-white p-6 shadow-sm space-y-3">
            <h1 className="font-display text-xl font-bold text-[#1D4734]">
              Q-Vault UI Recovery
            </h1>
            <p className="text-xs text-[#58635B]">
              An unexpected client error occurred while rendering the application.
            </p>
            <pre className="rounded-xl bg-[#F7F8F5] border border-[#DCE3DA] p-3 text-xs font-mono text-[#B91C1C] whitespace-pre-wrap break-words">
              {this.state.error.message}
            </pre>
            <button
              type="button"
              onClick={() => window.location.reload()}
              className="rounded-xl bg-[#1D4734] text-white px-4 py-2 text-xs font-semibold cursor-pointer"
            >
              Reload Q-Vault
            </button>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}

export const App: React.FC = () => {
  return (
    <RootErrorBoundary>
      <BrowserRouter>
        <AppProviders>
          <AppRouter />
        </AppProviders>
      </BrowserRouter>
    </RootErrorBoundary>
  );
};

export default App;
