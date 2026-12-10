import React from 'react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';

import { ErrorBoundary } from '../components/ErrorBoundary';
import { FirewallAndIntegrityPanel } from '../components/FirewallAndIntegrityPanel';
import { DashboardLayout } from '../layouts/DashboardLayout';
import { DebatePage } from '../pages/DebatePage';
import { EvidenceVerificationPage } from '../pages/EvidenceVerificationPage';
import { api, clearDemoToken, closeAuthTokenPrompt } from '../services/api';

beforeEach(() => {
  vi.restoreAllMocks();
  closeAuthTokenPrompt();
  clearDemoToken();
  vi.spyOn(api, 'getHealth').mockResolvedValue({
    status: 'ok',
    access_control: { token_required: false },
  });
});

describe('Phase 3.0 frontend reliability and keyboard access', () => {
  it('contains a page render failure and presents a safe recovery action', () => {
    vi.spyOn(console, 'error').mockImplementation(() => {});
    const suppressWindowError = (event) => event.preventDefault();
    window.addEventListener('error', suppressWindowError);
    function BrokenPage() {
      throw new Error('private render details');
    }

    try {
      render(
        <ErrorBoundary>
          <BrokenPage />
        </ErrorBoundary>
      );
    } finally {
      window.removeEventListener('error', suppressWindowError);
    }

    expect(screen.getByRole('alert')).toHaveTextContent('This page could not be displayed');
    expect(screen.getByRole('button', { name: 'Reload page' })).toBeInTheDocument();
    expect(screen.queryByText('private render details')).not.toBeInTheDocument();
  });

  it('provides a skip link to the main landmark', async () => {
    render(
      <MemoryRouter>
        <DashboardLayout theme="light" toggleTheme={() => {}}>
          <p>Workspace content</p>
        </DashboardLayout>
      </MemoryRouter>
    );

    const skipLink = screen.getByRole('link', { name: 'Skip to main content' });
    expect(skipLink).toHaveAttribute('href', '#main-content');
    expect(screen.getByRole('main')).toHaveAttribute('id', 'main-content');
    await waitFor(() => expect(api.getHealth).toHaveBeenCalledOnce());
  });

  it('traps focus in the access dialog and restores focus to its opener', async () => {
    render(
      <MemoryRouter>
        <DashboardLayout theme="light" toggleTheme={() => {}}>
          <p>Workspace content</p>
        </DashboardLayout>
      </MemoryRouter>
    );

    const opener = screen.getByRole('button', { name: 'Manage demo access token' });
    opener.focus();
    fireEvent.click(opener);
    const dialog = await screen.findByRole('dialog');
    const closeButton = within(dialog).getByRole('button', { name: 'Close access token dialog' });
    const submitButton = within(dialog).getByRole('button', { name: 'Verify & Unlock' });

    expect(document.activeElement).toBe(closeButton);
    fireEvent.keyDown(window, { key: 'Tab', shiftKey: true });
    expect(document.activeElement).toBe(submitButton);

    fireEvent.keyDown(window, { key: 'Escape' });
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
    expect(document.activeElement).toBe(opener);
  });

  it('supports keyboard navigation and submits an evidence claim through the verifier', async () => {
    vi.spyOn(api, 'getEvidenceClaims').mockResolvedValue([]);
    vi.spyOn(api, 'getManipulationDemos').mockResolvedValue([]);
    vi.spyOn(api, 'getVerificationSessions').mockResolvedValue([]);
    const verifyEvidence = vi.spyOn(api, 'verifyEvidence').mockResolvedValue({
      id: 41,
      submitted_at: '2026-12-10T10:00:00Z',
      claim_text: 'HDFC Bank reported a quarterly net profit increase.',
      source_domain: 'example.com',
      domain_trust_tier: 'UNVERIFIED_GENERAL',
      related_symbol: 'HDFCBANK.NS',
      verification_status: 'NEEDS VERIFICATION',
      verification_explanation: 'The supplied source needs independent review.',
      recommended_action: 'Check a primary company filing.',
      manipulation_flags: [],
    });

    render(
      <MemoryRouter>
        <EvidenceVerificationPage />
      </MemoryRouter>
    );

    const tabs = await screen.findAllByRole('tab');
    expect(tabs[0]).toHaveAttribute('aria-selected', 'true');
    fireEvent.keyDown(tabs[0], { key: 'ArrowRight' });
    const firewallTab = screen.getByRole('tab', { name: /Information Firewall/ });
    expect(firewallTab).toHaveAttribute('aria-selected', 'true');
    expect(document.activeElement).toBe(firewallTab);
    fireEvent.keyDown(firewallTab, { key: 'ArrowRight' });
    expect(screen.getByRole('tab', { name: /Classic Claim Verifier/ })).toHaveAttribute('aria-selected', 'true');

    const claim = 'HDFC Bank reported a quarterly net profit increase.';
    fireEvent.change(screen.getByLabelText(/Financial Claim/), { target: { value: claim } });
    fireEvent.change(screen.getByLabelText(/Related Stock/), { target: { value: 'HDFCBANK.NS' } });
    fireEvent.click(screen.getByRole('button', { name: /Run Evidence Verification/ }));

    await waitFor(() => expect(verifyEvidence).toHaveBeenCalledWith({
      claim_text: claim,
      source_url: null,
      related_symbol: 'HDFCBANK.NS',
    }));
    expect(within(screen.getByRole('tabpanel')).getByText('Claim #41 (Preserved Verbatim)')).toBeInTheDocument();
    expect(screen.getAllByText(claim)).toHaveLength(2);
  });

  it('reads and submits an uploaded PDF through the document inspection API', async () => {
    vi.spyOn(api, 'getFirewallDecisions').mockResolvedValue([]);
    vi.spyOn(api, 'getDocumentIntegrityRecords').mockResolvedValue([]);
    const inspectPdf = vi.spyOn(api, 'inspectPdfDocument').mockResolvedValue({
      action: 'REQUEST VERIFICATION',
      severity: 'LOW',
      verification_status: 'NEEDS VERIFICATION',
      allowed_into_research: false,
      prompt_injection_detected: false,
      detection_category: 'Unverified document',
      explanation: 'Document content was inspected for this session.',
      recommended_action: 'Verify factual claims against a primary source.',
      document_sha256: 'a'.repeat(64),
      integrity_note: 'The uploaded bytes were hashed.',
      triggered_indicators: [],
    });
    const file = new File(['%PDF-1.4\nMock report'], 'quarterly-report.pdf', { type: 'application/pdf' });

    render(<FirewallAndIntegrityPanel />);
    fireEvent.change(screen.getByLabelText(/Optional File Upload/), { target: { files: [file] } });
    await screen.findByText('Document Mode (PDF): quarterly-report.pdf');
    fireEvent.click(screen.getByRole('button', { name: 'Inspect PDF Document & Hash' }));

    await waitFor(() => expect(inspectPdf).toHaveBeenCalledOnce());
    const payload = inspectPdf.mock.calls[0][0];
    expect(payload.filename).toBe('quarterly-report.pdf');
    expect(payload.content_base64).toMatch(/^data:application\/pdf;base64,/);
    expect(screen.getByText('The uploaded bytes were hashed.')).toBeInTheDocument();
  });

  it('runs and displays the deterministic multi-agent debate workflow', async () => {
    vi.spyOn(api, 'getDebateSessions').mockResolvedValue([]);
    const makeAgent = (display_name) => ({
      display_name,
      execution_mode: 'DETERMINISTIC_FALLBACK',
      confidence_score: 0.55,
      thesis: `${display_name} assessment from available data.`,
      supporting_arguments: ['Market context is available for review.'],
      key_assumptions: ['No live provider narrative was used.'],
      potential_weaknesses: ['Historical inputs may be incomplete.'],
    });
    const runDebate = vi.spyOn(api, 'runDebate').mockResolvedValue({
      id: 6,
      stock_symbol: 'RELIANCE.NS',
      company_name: 'Reliance Industries',
      created_at: '2026-12-10T10:00:00Z',
      execution_mode: 'DETERMINISTIC_FALLBACK',
      execution_mode_notice: 'Deterministic reasoning summary for review.',
      overall_score: 0.25,
      risk_level: 'MEDIUM',
      chief_judge: {
        evidence_quality: 'LIMITED',
        confidence_score: 0.55,
        confidence_level: 'Medium',
        final_thesis: 'Available signals are mixed and require source review.',
        final_explanation: 'This synthesis is educational and uncertain.',
        agreement_points: [],
        disagreement_points: [],
        rejected_unsupported_claims: [],
        key_uncertainties: [],
      },
      bull_analyst: makeAgent('Bull Analyst'),
      bear_analyst: makeAgent('Bear Analyst'),
      risk_analyst: makeAgent('Risk Analyst'),
    });

    render(
      <MemoryRouter>
        <DebatePage />
      </MemoryRouter>
    );
    fireEvent.click(await screen.findByRole('button', { name: 'Run Debate (RELIANCE.NS)' }));

    await waitFor(() => expect(runDebate).toHaveBeenCalledWith('RELIANCE.NS', false));
    expect(await screen.findByText('Available signals are mixed and require source review.')).toBeInTheDocument();
    expect(screen.getAllByText('Deterministic Analysis').length).toBeGreaterThan(0);
  });
});
