import React from 'react';
import { Navigate, Route, Routes } from 'react-router-dom';
import { useTheme } from './hooks/useTheme';
import { DashboardLayout } from './layouts/DashboardLayout';
import { OverviewPage } from './pages/OverviewPage';
import { ResearchDeskPage } from './pages/ResearchDeskPage';
import { MarketNewsPage } from './pages/MarketNewsPage';
import { EvidenceVerificationPage } from './pages/EvidenceVerificationPage';
import { AboutPage } from './pages/AboutPage';

export default function App() {
  const { theme, toggleTheme } = useTheme();

  return (
    <DashboardLayout theme={theme} toggleTheme={toggleTheme}>
      <Routes>
        <Route path="/" element={<OverviewPage />} />
        <Route path="/research" element={<ResearchDeskPage />} />
        <Route path="/news" element={<MarketNewsPage />} />
        <Route path="/verify" element={<EvidenceVerificationPage />} />
        <Route path="/about" element={<AboutPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </DashboardLayout>
  );
}
