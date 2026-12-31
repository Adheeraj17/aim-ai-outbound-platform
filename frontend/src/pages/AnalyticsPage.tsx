import React, { useEffect, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Download } from 'lucide-react';
import { apiRequest, downloadFile } from '../api/client';
import { ErrorBanner, LoadingState, StatCard } from '../components/UI';

const COLORS = ['#4f46e5', '#10b981', '#0ea5e9', '#f59e0b', '#ec4899', '#8b5cf6', '#f43f5e'];

interface AnalyticsData {
  summary: {
    total_leads: number;
    total_calls: number;
    answered_calls: number;
    missed_calls: number;
    interested_customers: number;
    not_interested_customers: number;
    callback_requests: number;
    visits_scheduled: number;
    leads_converted: number;
    conversion_percentage: number;
    avg_call_duration: number;
  };
  campaign_performance: Array<{ campaign_name: string; total_calls: number; answered_calls: number; interested: number }>;
  course_interest: Array<{ course: string; leads: number; interested: number; admissions: number }>;
  language_performance: Array<{ language: string; calls: number; answered: number; interested: number }>;
  outcome_breakdown: Array<{ outcome: string; count: number }>;
}

export function AnalyticsPage() {
  const [data, setData] = useState<AnalyticsData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiRequest<AnalyticsData>('/api/analytics/summary');
      setData(res);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load analytics.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  if (loading) return <LoadingState message="Calculating analytics from database..." />;
  if (error) return <ErrorBanner message={error} onRetry={load} />;
  if (!data) return null;

  const s = data.summary;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white">Analytics & Reports</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Interested leads are tracked separately from human-verified admissions.
          </p>
        </div>
        <div className="flex gap-2">
          <button onClick={() => downloadFile('/api/analytics/export?format=csv', 'aim_computers_analytics.csv')} className="btn-secondary">
            <Download className="w-4 h-4" /> Export CSV
          </button>
          <button onClick={() => downloadFile('/api/analytics/export?format=xlsx', 'aim_computers_analytics.xlsx')} className="btn-primary">
            <Download className="w-4 h-4" /> Export Excel
          </button>
        </div>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-5 gap-4">
        <StatCard label="Total Calls" value={s.total_calls} accent="indigo" />
        <StatCard label="Answered / Missed" value={`${s.answered_calls} / ${s.missed_calls}`} accent="sky" />
        <StatCard label="Interested Leads" value={s.interested_customers} accent="emerald" />
        <StatCard label="Verified Admissions" value={s.leads_converted} subtext={`${s.conversion_percentage}% conversion`} accent="emerald" />
        <StatCard label="Avg Call Duration" value={`${s.avg_call_duration}s`} accent="violet" />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="card p-5">
          <h3 className="text-base font-semibold mb-4">Course-Wise Interest & Verified Admissions</h3>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.course_interest}>
                <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                <XAxis dataKey="course" tick={{ fontSize: 11 }} />
                <YAxis allowDecimals={false} />
                <Tooltip />
                <Legend />
                <Bar dataKey="leads" name="Total Leads" fill="#4f46e5" radius={[4, 4, 0, 0]} />
                <Bar dataKey="interested" name="Interested" fill="#0ea5e9" radius={[4, 4, 0, 0]} />
                <Bar dataKey="admissions" name="Verified Admissions" fill="#10b981" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card p-5">
          <h3 className="text-base font-semibold mb-4">Language-Wise Calling Performance</h3>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.language_performance}>
                <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                <XAxis dataKey="language" tick={{ fontSize: 12 }} />
                <YAxis allowDecimals={false} />
                <Tooltip />
                <Legend />
                <Bar dataKey="calls" name="Calls" fill="#6366f1" radius={[4, 4, 0, 0]} />
                <Bar dataKey="answered" name="Answered" fill="#14b8a6" radius={[4, 4, 0, 0]} />
                <Bar dataKey="interested" name="Interested" fill="#f59e0b" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card p-5">
          <h3 className="text-base font-semibold mb-4">Campaign Performance</h3>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.campaign_performance}>
                <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                <XAxis dataKey="campaign_name" tick={{ fontSize: 11 }} />
                <YAxis allowDecimals={false} />
                <Tooltip />
                <Legend />
                <Bar dataKey="total_calls" name="Calls" fill="#4f46e5" />
                <Bar dataKey="answered_calls" name="Answered" fill="#0ea5e9" />
                <Bar dataKey="interested" name="Interested" fill="#10b981" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card p-5">
          <h3 className="text-base font-semibold mb-4">Call Outcomes Distribution</h3>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={data.outcome_breakdown} dataKey="count" nameKey="outcome" cx="50%" cy="50%" outerRadius={95} label>
                  {data.outcome_breakdown.map((_, idx) => (
                    <Cell key={idx} fill={COLORS[idx % COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip />
                <Legend />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  );
}
