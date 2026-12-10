import React from 'react';
import { Navigate, Route, Routes } from 'react-router-dom';
import { useTheme } from './hooks/useTheme';
import { DashboardLayout } from './layouts/DashboardLayout';
import { OverviewPage } from './pages/OverviewPage';
import { ResearchDeskPage } from './pages/ResearchDeskPage';
import { DebatePage } from './pages/DebatePage';
import { ForecastPage } from './pages/ForecastPage';
import { MarketNewsPage } from './pages/MarketNewsPage';
import { EvidenceVerificationPage } from './pages/EvidenceVerificationPage';
import { MarketShockPage } from './pages/MarketShockPage';
import { PortfolioPage } from './pages/PortfolioPage';
import { ResearchMemoryPage } from './pages/ResearchMemoryPage';
import { ReportsPage } from './pages/ReportsPage';
import { DailyBriefingPage } from './pages/DailyBriefingPage';
import { AboutPage } from './pages/AboutPage';

export default function App() {
  const { theme, toggleTheme } = useTheme();

  return (
    <DashboardLayout theme={theme} toggleTheme={toggleTheme}>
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
    </DashboardLayout>
  );
}
