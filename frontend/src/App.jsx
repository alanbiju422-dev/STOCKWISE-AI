import React, { Suspense, lazy } from 'react';
import { Navigate, Route, Routes, useLocation } from 'react-router-dom';
import { useTheme } from './hooks/useTheme';
import { DashboardLayout } from './layouts/DashboardLayout';
import { LoadingPanel } from './components/StateFeedback';
import { ErrorBoundary } from './components/ErrorBoundary';

const OverviewPage = lazy(() => import('./pages/OverviewPage').then((m) => ({ default: m.OverviewPage })));
const ResearchDeskPage = lazy(() =>
  import('./pages/ResearchDeskPage').then((m) => ({ default: m.ResearchDeskPage }))
);
const DebatePage = lazy(() => import('./pages/DebatePage').then((m) => ({ default: m.DebatePage })));
const ForecastPage = lazy(() => import('./pages/ForecastPage').then((m) => ({ default: m.ForecastPage })));
const MarketNewsPage = lazy(() => import('./pages/MarketNewsPage').then((m) => ({ default: m.MarketNewsPage })));
const EvidenceVerificationPage = lazy(() =>
  import('./pages/EvidenceVerificationPage').then((m) => ({ default: m.EvidenceVerificationPage }))
);
const MarketShockPage = lazy(() => import('./pages/MarketShockPage').then((m) => ({ default: m.MarketShockPage })));
const PortfolioPage = lazy(() => import('./pages/PortfolioPage').then((m) => ({ default: m.PortfolioPage })));
const ResearchMemoryPage = lazy(() =>
  import('./pages/ResearchMemoryPage').then((m) => ({ default: m.ResearchMemoryPage }))
);
const ReportsPage = lazy(() => import('./pages/ReportsPage').then((m) => ({ default: m.ReportsPage })));
const DailyBriefingPage = lazy(() =>
  import('./pages/DailyBriefingPage').then((m) => ({ default: m.DailyBriefingPage }))
);
const AboutPage = lazy(() => import('./pages/AboutPage').then((m) => ({ default: m.AboutPage })));

export default function App() {
  const { theme, toggleTheme } = useTheme();
  const location = useLocation();

  return (
    <DashboardLayout theme={theme} toggleTheme={toggleTheme}>
      <ErrorBoundary key={location.pathname}>
        <Suspense fallback={<LoadingPanel message="Loading STOCKWISE AI workspace module..." />}>
          <Routes>
            <Route path="/" element={<OverviewPage />} />
            <Route path="/briefing" element={<DailyBriefingPage />} />
            <Route path="/research" element={<ResearchDeskPage />} />
            <Route path="/debate" element={<DebatePage />} />
            <Route path="/forecast" element={<ForecastPage />} />
            <Route path="/portfolio" element={<PortfolioPage />} />
            <Route path="/news" element={<MarketNewsPage />} />
            <Route path="/verify" element={<EvidenceVerificationPage />} />
            <Route path="/shock" element={<MarketShockPage />} />
            <Route path="/memory" element={<ResearchMemoryPage />} />
            <Route path="/reports" element={<ReportsPage />} />
            <Route path="/about" element={<AboutPage />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </Suspense>
      </ErrorBoundary>
    </DashboardLayout>
  );
}
