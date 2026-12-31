import React, { useEffect, useState } from 'react';
import {
  Area,
  AreaChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  Briefcase,
  CalendarCheck,
  CheckCircle2,
  Clock,
  PhoneCall,
  PhoneForwarded,
  ShieldCheck,
  Sparkles,
  TrendingUp,
  UserCheck,
  Users,
} from 'lucide-react';
import { apiRequest } from '../api/client';
import { ErrorBanner, LoadingState, StatCard, StatusBadge } from '../components/UI';
import { NavKey } from '../types';

interface OverviewResponse {
  metrics: {
    total_leads: number;
    eligible_leads: number;
    consent_verified_leads: number;
    calls_attempted: number;
    calls_answered: number;
    successful_conversations: number;
    interested_customers: number;
    callback_requests: number;
    consultation_requests?: number;
    institute_visit_bookings: number;
    admissions_confirmed: number;
    software_enquiries: number;
    conversion_rate: number;
    avg_call_duration: number;
    call_success_rate: number;
    dnc_suppressed_count: number;
    active_campaigns: number;
  };
  trends: Array<{ period: string; calls: number; answered: number; interested: number; leads_added: number }>;
  recent_calls: Array<{
    id: number;
    lead_name: string;
    phone_number: string;
    outcome: string;
    detected_language: string;
    duration_seconds: number;
    is_test_call: boolean;
    started_at: string;
  }>;
}

export function OverviewPage({ onNavigate }: { onNavigate: (nav: NavKey) => void }) {
  const [period, setPeriod] = useState<'daily' | 'weekly' | 'monthly'>('daily');
  const [data, setData] = useState<OverviewResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async (p = period) => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiRequest<OverviewResponse>(`/api/dashboard/overview?period=${p}`);
      setData(res);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load dashboard metrics.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load(period);
  }, [period]);

  if (loading && !data) return <LoadingState message="Loading live dashboard metrics from database..." />;
  if (error) return <ErrorBanner message={error} onRetry={() => load(period)} />;
  if (!data) return null;

  const m = data.metrics;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white">Executive Overview</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Real-time metrics computed directly from AIM COMPUTERS database records (no synthetic demo numbers).
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button onClick={() => onNavigate('leads')} className="btn-secondary">
            Manage Leads
          </button>
          <button onClick={() => onNavigate('calling')} className="btn-primary">
            <PhoneCall className="w-4 h-4" /> Open AI Calling Workbench
          </button>
        </div>
      </div>

      {/* Core 6 Document Dashboard KPIs */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-4">
        <StatCard label="Total Customers" value={m.total_leads} subtext={`${m.eligible_leads} eligible`} icon={<Users className="w-5 h-5" />} accent="indigo" />
        <StatCard label="Total Calls" value={m.calls_attempted} subtext={`${m.active_campaigns} active campaigns`} icon={<PhoneCall className="w-5 h-5" />} accent="violet" />
        <StatCard label="Answered Calls" value={m.calls_answered} subtext={`${m.call_success_rate}% success`} icon={<CheckCircle2 className="w-5 h-5" />} accent="emerald" />
        <StatCard label="Interested Customers" value={m.interested_customers} icon={<TrendingUp className="w-5 h-5" />} accent="emerald" />
        <StatCard label="Callback Requests" value={m.callback_requests} icon={<PhoneForwarded className="w-5 h-5" />} accent="amber" />
        <StatCard label="Consultation Requests" value={m.consultation_requests ?? m.institute_visit_bookings} icon={<CalendarCheck className="w-5 h-5" />} accent="sky" />
      </div>

      {/* Extended Compliance & Conversion KPIs */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-4">
        <StatCard label="Consent-Verified" value={m.consent_verified_leads} icon={<ShieldCheck className="w-4 h-4" />} accent="sky" />
        <StatCard label="Successful Conv." value={m.successful_conversations} icon={<Sparkles className="w-4 h-4" />} accent="indigo" />
        <StatCard label="Software Enquiries" value={m.software_enquiries} icon={<Briefcase className="w-4 h-4" />} accent="violet" />
        <StatCard label="Admissions Verified" value={m.admissions_confirmed} icon={<UserCheck className="w-4 h-4" />} accent="emerald" />
        <StatCard label="Conversion Rate" value={`${m.conversion_rate}%`} icon={<TrendingUp className="w-4 h-4" />} accent="emerald" />
        <StatCard label="Avg Call Duration" value={`${m.avg_call_duration}s`} icon={<Clock className="w-4 h-4" />} accent="sky" />
      </div>

      {/* Trends Chart + Recent Calls */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="card p-5 lg:col-span-2">
          <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
            <div>
              <h3 className="text-base font-semibold text-slate-900 dark:text-white">Calling & Lead Activity Trends</h3>
              <p className="text-xs text-slate-500 dark:text-slate-400">Live database records over time</p>
            </div>
            <div className="inline-flex rounded-lg border border-slate-200 dark:border-slate-700 p-0.5 bg-slate-50 dark:bg-slate-800">
              {(['daily', 'weekly', 'monthly'] as const).map((p) => (
                <button
                  key={p}
                  onClick={() => setPeriod(p)}
                  className={`px-3 py-1 rounded-md text-xs font-medium capitalize transition-colors ${
                    period === p
                      ? 'bg-indigo-600 text-white'
                      : 'text-slate-600 dark:text-slate-300 hover:text-slate-900'
                  }`}
                >
                  {p}
                </button>
              ))}
            </div>
          </div>

          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={data.trends}>
                <CartesianGrid strokeDasharray="3 3" stroke="#94a3b8" opacity={0.2} />
                <XAxis dataKey="period" tick={{ fontSize: 11 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Area type="monotone" dataKey="calls" name="Calls Attempted" stroke="#4f46e5" fill="#4f46e5" fillOpacity={0.18} />
                <Area type="monotone" dataKey="answered" name="Answered" stroke="#0ea5e9" fill="#0ea5e9" fillOpacity={0.15} />
                <Area type="monotone" dataKey="interested" name="Interested / Positive" stroke="#10b981" fill="#10b981" fillOpacity={0.2} />
                <Area type="monotone" dataKey="leads_added" name="Leads Added" stroke="#f59e0b" fill="#f59e0b" fillOpacity={0.12} />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card p-5 flex flex-col">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-base font-semibold text-slate-900 dark:text-white">Recent Calls</h3>
            <button onClick={() => onNavigate('calls')} className="text-xs font-medium text-indigo-600 hover:underline">
              View all
            </button>
          </div>

          {data.recent_calls.length === 0 ? (
            <div className="flex-1 flex flex-col items-center justify-center text-center py-8 text-slate-500 dark:text-slate-400">
              <PhoneCall className="w-8 h-8 opacity-40 mb-2" />
              <p className="text-sm font-medium">No calls recorded yet</p>
              <p className="text-xs mt-1">Add a consent-verified lead and run a safe test call in AI Calling.</p>
            </div>
          ) : (
            <div className="space-y-3">
              {data.recent_calls.map((c) => (
                <div
                  key={c.id}
                  className="p-3 rounded-lg border border-slate-200/70 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-800/40"
                >
                  <div className="flex items-center justify-between gap-2">
                    <p className="text-sm font-semibold text-slate-900 dark:text-white truncate">{c.lead_name}</p>
                    <StatusBadge status={c.outcome} />
                  </div>
                  <div className="flex items-center justify-between text-xs text-slate-500 dark:text-slate-400 mt-1">
                    <span>{c.phone_number} • {c.detected_language}</span>
                    <span>{c.duration_seconds}s {c.is_test_call ? '(TEST)' : ''}</span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
