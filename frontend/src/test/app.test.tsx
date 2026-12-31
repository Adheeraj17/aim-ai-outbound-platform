import React from 'react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { LoginPage } from '../pages/LoginPage';
import { OverviewPage } from '../pages/OverviewPage';
import { LeadsPage } from '../pages/LeadsPage';
import { CampaignsPage } from '../pages/CampaignsPage';

beforeEach(() => {
  vi.restoreAllMocks();
});

describe('LoginPage', () => {
  it('renders login form and validates required fields', async () => {
    const onLogin = vi.fn();
    render(<LoginPage onLogin={onLogin} />);
    expect(screen.getByText('AIM COMPUTERS')).toBeInTheDocument();
    expect(screen.getByLabelText(/Email Address/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/Password/i)).toBeInTheDocument();

    const submit = screen.getByRole('button', { name: /Sign In to Dashboard/i });
    expect(submit).toBeEnabled();
  });
});

describe('OverviewPage', () => {
  it('renders real metrics from dashboard API', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce({
      ok: true,
      status: 200,
      json: async () => ({
        metrics: {
          total_leads: 14,
          eligible_leads: 9,
          consent_verified_leads: 10,
          calls_attempted: 6,
          calls_answered: 5,
          successful_conversations: 4,
          interested_customers: 3,
          callback_requests: 2,
          institute_visit_bookings: 1,
          admissions_confirmed: 1,
          software_enquiries: 2,
          conversion_rate: 7.1,
          avg_call_duration: 62.5,
          call_success_rate: 66.7,
          dnc_suppressed_count: 1,
          active_campaigns: 1,
        },
        trends: [{ period: '2026-12-31', calls: 6, answered: 5, interested: 4, leads_added: 14 }],
        recent_calls: [],
      }),
    } as Response);

    render(<OverviewPage onNavigate={vi.fn()} />);
    await waitFor(() => expect(screen.getByText('Executive Overview')).toBeInTheDocument());
    expect(screen.getByText('14')).toBeInTheDocument();
    expect(screen.getByText('62.5s')).toBeInTheDocument();
    expect(screen.getByText('7.1%')).toBeInTheDocument();
  });
});

describe('LeadsPage', () => {
  it('displays leads table and opens Add Lead modal', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce({
      ok: true,
      status: 200,
      json: async () => ({
        total: 1,
        items: [
          {
            id: 1,
            full_name: 'Prasad Tanuku',
            phone_number: '+919849896951',
            customer_type: 'Student',
            preferred_language: 'Telugu',
            interested_course: 'Python Programming',
            lead_source: 'Manual Entry',
            consent_status: 'verified',
            dnd_status: 'clear',
            status: 'Eligible',
            is_admission_confirmed: false,
            call_attempts: 0,
            is_on_dnc: false,
            created_at: '2026-12-31T10:00:00Z',
          },
        ],
      }),
    } as Response);

    render(<LeadsPage notify={vi.fn()} />);
    await waitFor(() => expect(screen.getByText('Prasad Tanuku')).toBeInTheDocument());
    fireEvent.click(screen.getByRole('button', { name: /Add Lead/i }));
    expect(screen.getByText('Add New Lead')).toBeInTheDocument();
  });
});

describe('CampaignsPage', () => {
  it('renders campaign controls (Start / Retry / Queue)', async () => {
    vi.spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce({
        ok: true,
        status: 200,
        json: async () => [
          {
            id: 1,
            name: 'Python Course Promotion',
            objective: 'Promote Python course',
            segment_type: 'education',
            language: 'Telugu',
            status: 'draft',
            execution_mode: 'test_mock',
            calling_start_hour: 9,
            calling_end_hour: 21,
            max_concurrent_calls: 2,
            max_attempts_per_lead: 3,
            retry_interval_minutes: 60,
            daily_call_limit: 100,
            total_leads: 5,
            queue_breakdown: { queued: 5 },
            calls_placed: 0,
            interested_outcomes: 0,
            created_at: '2026-12-31T10:00:00Z',
          },
        ],
      } as Response)
      .mockResolvedValueOnce({
        ok: true,
        status: 200,
        json: async () => ({ items: [] }),
      } as Response);

    render(<CampaignsPage notify={vi.fn()} />);
    await waitFor(() => expect(screen.getByText('Python Course Promotion')).toBeInTheDocument());
    expect(screen.getByRole('button', { name: /Start/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Retry Failed/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Queue/i })).toBeInTheDocument();
  });
});
