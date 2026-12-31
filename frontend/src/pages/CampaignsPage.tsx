import React, { useEffect, useState } from 'react';
import { Eye, Pause, Play, Plus, RefreshCw, Square } from 'lucide-react';
import { apiRequest } from '../api/client';
import { EmptyState, ErrorBanner, LoadingState, Modal, StatusBadge } from '../components/UI';
import { Campaign, Lead } from '../types';

const CAMPAIGN_PRESETS = [
  { name: 'MS Office Promotion', course: 'MS Office', segment: 'education', objective: 'Promote practical MS Office (Word, Excel, PowerPoint) training to students and office beginners.' },
  { name: 'Python Course Promotion', course: 'Python Programming', segment: 'education', objective: 'Introduce beginner-friendly Python programming course and offer counselling.' },
  { name: 'Java Course Promotion', course: 'Java Programming', segment: 'education', objective: 'Promote Core Java & OOP programming classes at AIM COMPUTERS, Tanuku.' },
  { name: 'C and C++ Course Promotion', course: 'C Programming', segment: 'education', objective: 'Help college & school students build strong C and C++ programming fundamentals.' },
  { name: 'General Computer Education', course: '', segment: 'general', objective: 'Reach prospective students and parents for computer courses counselling and institute visits.' },
  { name: 'Business Software Solutions', course: '', segment: 'software', objective: 'Identify local Tanuku businesses needing billing, inventory, websites, or custom software.' },
];

export function CampaignsPage({ notify }: { notify: (type: 'success' | 'error', msg: string) => void }) {
  const [campaigns, setCampaigns] = useState<Campaign[]>([]);
  const [leads, setLeads] = useState<Lead[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [showCreate, setShowCreate] = useState(false);
  const [detailCampaign, setDetailCampaign] = useState<Campaign | null>(null);

  const [form, setForm] = useState({
    name: '',
    objective: '',
    segment_type: 'education',
    target_course: '',
    language: 'Telugu',
    custom_script_notes: '',
    execution_mode: 'test_mock' as 'test_mock' | 'production',
    calling_start_hour: 9,
    calling_end_hour: 21,
    max_concurrent_calls: 2,
    max_attempts_per_lead: 3,
    retry_interval_minutes: 60,
    daily_call_limit: 100,
    lead_ids: [] as number[],
  });

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const [cRes, lRes] = await Promise.all([
        apiRequest<Campaign[]>('/api/campaigns'),
        apiRequest<{ items: Lead[] }>('/api/leads?limit=300'),
      ]);
      setCampaigns(cRes);
      setLeads(lRes.items);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load campaigns.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const applyPreset = (p: (typeof CAMPAIGN_PRESETS)[number]) => {
    setForm((prev) => ({
      ...prev,
      name: p.name,
      target_course: p.course,
      segment_type: p.segment,
      objective: p.objective,
    }));
  };

  const toggleLead = (id: number) => {
    setForm((prev) => ({
      ...prev,
      lead_ids: prev.lead_ids.includes(id)
        ? prev.lead_ids.filter((x) => x !== id)
        : [...prev.lead_ids, id],
    }));
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await apiRequest<Campaign & { attached_eligible?: number; skipped_ineligible?: number }>('/api/campaigns', {
        method: 'POST',
        body: JSON.stringify(form),
      });
      notify(
        'success',
        `Campaign "${res.name}" created (${res.attached_eligible ?? 0} eligible queued, ${res.skipped_ineligible ?? 0} skipped).`
      );
      setShowCreate(false);
      load();
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Failed to create campaign.');
    }
  };

  const runAction = async (id: number, action: 'start' | 'pause' | 'resume' | 'stop' | 'retry-failed') => {
    try {
      const qs = action === 'start' || action === 'resume' || action === 'retry-failed' ? '?ignore_calling_hours=true' : '';
      await apiRequest(`/api/campaigns/${id}/${action}${qs}`, { method: 'POST' });
      notify('success', `Campaign ${action.replace('-', ' ')} executed successfully.`);
      load();
      if (detailCampaign?.id === id) {
        const refreshed = await apiRequest<Campaign>(`/api/campaigns/${id}`);
        setDetailCampaign(refreshed);
      }
    } catch (err) {
      notify('error', err instanceof Error ? err.message : `Campaign ${action} failed.`);
    }
  };

  const openDetail = async (id: number) => {
    try {
      const detail = await apiRequest<Campaign>(`/api/campaigns/${id}`);
      setDetailCampaign(detail);
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Could not load campaign queue.');
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white">Outbound Calling Campaigns</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Configure course or software promotion campaigns with calling hours, concurrency limits, and retry rules.
          </p>
        </div>
        <button onClick={() => setShowCreate(true)} className="btn-primary">
          <Plus className="w-4 h-4" /> New Campaign
        </button>
      </div>

      {loading ? (
        <LoadingState message="Loading campaigns..." />
      ) : error ? (
        <ErrorBanner message={error} onRetry={load} />
      ) : campaigns.length === 0 ? (
        <EmptyState
          title="No calling campaigns yet"
          description="Create a campaign for MS Office, Python, Java, C/C++, General Computer Education, or Business Software Solutions."
          action={<button onClick={() => setShowCreate(true)} className="btn-primary"><Plus className="w-4 h-4" /> Create Campaign</button>}
        />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          {campaigns.map((c) => (
            <div key={c.id} className="card p-5 flex flex-col justify-between gap-4">
              <div>
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <h3 className="text-base font-semibold text-slate-900 dark:text-white">{c.name}</h3>
                    <p className="text-xs text-slate-500 mt-0.5">
                      {c.segment_type} • {c.language} • Mode: <strong>{c.execution_mode === 'test_mock' ? 'TEST / MOCK' : 'PRODUCTION'}</strong>
                    </p>
                  </div>
                  <StatusBadge status={c.status} />
                </div>
                <p className="text-sm text-slate-600 dark:text-slate-300 mt-2">{c.objective}</p>

                <div className="grid grid-cols-3 gap-2 mt-4 text-center text-xs">
                  <div className="p-2.5 rounded-lg bg-slate-50 dark:bg-slate-800/70">
                    <p className="text-slate-500">Leads</p>
                    <p className="text-lg font-bold">{c.total_leads}</p>
                  </div>
                  <div className="p-2.5 rounded-lg bg-slate-50 dark:bg-slate-800/70">
                    <p className="text-slate-500">Calls Placed</p>
                    <p className="text-lg font-bold">{c.calls_placed}</p>
                  </div>
                  <div className="p-2.5 rounded-lg bg-slate-50 dark:bg-slate-800/70">
                    <p className="text-slate-500">Interested</p>
                    <p className="text-lg font-bold text-emerald-600">{c.interested_outcomes}</p>
                  </div>
                </div>

                <p className="text-xs text-slate-500 mt-3">
                  Hours: {c.calling_start_hour}:00–{c.calling_end_hour}:00 IST • Max Concurrent: {c.max_concurrent_calls} • Max Attempts: {c.max_attempts_per_lead} • Daily Limit: {c.daily_call_limit}
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-2 pt-3 border-t border-slate-200 dark:border-slate-800">
                {c.status === 'draft' && (
                  <button onClick={() => runAction(c.id, 'start')} className="btn-primary text-xs">
                    <Play className="w-3.5 h-3.5" /> Start
                  </button>
                )}
                {c.status === 'running' && (
                  <button onClick={() => runAction(c.id, 'pause')} className="btn-secondary text-xs">
                    <Pause className="w-3.5 h-3.5" /> Pause
                  </button>
                )}
                {c.status === 'paused' && (
                  <button onClick={() => runAction(c.id, 'resume')} className="btn-primary text-xs">
                    <Play className="w-3.5 h-3.5" /> Resume
                  </button>
                )}
                {['running', 'paused'].includes(c.status) && (
                  <button onClick={() => runAction(c.id, 'stop')} className="btn-danger text-xs">
                    <Square className="w-3.5 h-3.5" /> Stop
                  </button>
                )}
                <button onClick={() => runAction(c.id, 'retry-failed')} className="btn-secondary text-xs">
                  <RefreshCw className="w-3.5 h-3.5" /> Retry Failed
                </button>
                <button onClick={() => openDetail(c.id)} className="btn-secondary text-xs ml-auto">
                  <Eye className="w-3.5 h-3.5" /> Queue
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Create Campaign Modal */}
      <Modal open={showCreate} title="Create Outbound Calling Campaign" onClose={() => setShowCreate(false)} maxWidth="max-w-3xl">
        <div className="mb-4">
          <p className="label">Quick AIM COMPUTERS Presets</p>
          <div className="flex flex-wrap gap-1.5">
            {CAMPAIGN_PRESETS.map((p) => (
              <button
                key={p.name}
                type="button"
                onClick={() => applyPreset(p)}
                className="text-xs px-2.5 py-1 rounded-full border border-indigo-200 dark:border-indigo-800 bg-indigo-50/70 dark:bg-indigo-950/50 text-indigo-700 dark:text-indigo-300 hover:bg-indigo-100"
              >
                {p.name}
              </button>
            ))}
          </div>
        </div>

        <form onSubmit={handleCreate} className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="label">Campaign Name *</label>
            <input className="input" required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="e.g., Python Course Promotion" />
          </div>
          <div>
            <label className="label">Segment</label>
            <select className="input" value={form.segment_type} onChange={(e) => setForm({ ...form, segment_type: e.target.value })}>
              <option value="education">Education (Students & Parents)</option>
              <option value="software">Business Software Solutions</option>
              <option value="general">General Computer Education</option>
              <option value="custom">Custom</option>
            </select>
          </div>
          <div className="sm:col-span-2">
            <label className="label">Campaign Objective *</label>
            <textarea className="input" required rows={2} value={form.objective} onChange={(e) => setForm({ ...form, objective: e.target.value })} />
          </div>
          <div>
            <label className="label">Primary Language</label>
            <select className="input" value={form.language} onChange={(e) => setForm({ ...form, language: e.target.value })}>
              <option value="Telugu">Telugu</option>
              <option value="English">English</option>
              <option value="Telugu-English">Telugu-English</option>
              <option value="Hindi">Hindi</option>
            </select>
          </div>
          <div>
            <label className="label">Execution Mode</label>
            <select className="input" value={form.execution_mode} onChange={(e) => setForm({ ...form, execution_mode: e.target.value as 'test_mock' | 'production' })}>
              <option value="test_mock">Test / Mock Mode (Safe Local Testing)</option>
              <option value="production">Production Mode (Requires TRAI/DLT Verification)</option>
            </select>
          </div>
          <div>
            <label className="label">Calling Start Hour (IST, min 9)</label>
            <input type="number" min={9} max={20} className="input" value={form.calling_start_hour} onChange={(e) => setForm({ ...form, calling_start_hour: Number(e.target.value) })} />
          </div>
          <div>
            <label className="label">Calling End Hour (IST, max 21)</label>
            <input type="number" min={10} max={21} className="input" value={form.calling_end_hour} onChange={(e) => setForm({ ...form, calling_end_hour: Number(e.target.value) })} />
          </div>
          <div>
            <label className="label">Max Simultaneous Calls</label>
            <input type="number" min={1} max={50} className="input" value={form.max_concurrent_calls} onChange={(e) => setForm({ ...form, max_concurrent_calls: Number(e.target.value) })} />
          </div>
          <div>
            <label className="label">Max Attempts per Lead</label>
            <input type="number" min={1} max={5} className="input" value={form.max_attempts_per_lead} onChange={(e) => setForm({ ...form, max_attempts_per_lead: Number(e.target.value) })} />
          </div>
          <div>
            <label className="label">Retry Interval (minutes)</label>
            <input type="number" min={5} max={1440} className="input" value={form.retry_interval_minutes} onChange={(e) => setForm({ ...form, retry_interval_minutes: Number(e.target.value) })} />
          </div>
          <div>
            <label className="label">Daily Call Limit</label>
            <input type="number" min={1} max={10000} className="input" value={form.daily_call_limit} onChange={(e) => setForm({ ...form, daily_call_limit: Number(e.target.value) })} />
          </div>
          <div className="sm:col-span-2">
            <label className="label">Select Leads ({form.lead_ids.length} selected)</label>
            <div className="max-h-40 overflow-y-auto border border-slate-200 dark:border-slate-700 rounded-lg divide-y divide-slate-100 dark:divide-slate-800">
              {leads.length === 0 ? (
                <p className="p-3 text-xs text-slate-500">No leads available yet. Add leads first.</p>
              ) : (
                leads.map((l) => (
                  <label key={l.id} className="flex items-center justify-between px-3 py-2 text-xs cursor-pointer hover:bg-slate-50 dark:hover:bg-slate-800/50">
                    <span className="flex items-center gap-2">
                      <input type="checkbox" checked={form.lead_ids.includes(l.id)} onChange={() => toggleLead(l.id)} />
                      <strong>{l.full_name}</strong> ({l.phone_number})
                    </span>
                    <StatusBadge status={l.consent_status === 'verified' && !l.is_on_dnc ? l.status : 'Consent Pending'} />
                  </label>
                ))
              )}
            </div>
          </div>
          <div className="sm:col-span-2 flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setShowCreate(false)} className="btn-secondary">Cancel</button>
            <button type="submit" className="btn-primary">Create Campaign</button>
          </div>
        </form>
      </Modal>

      {/* Campaign Queue Modal */}
      <Modal open={!!detailCampaign} title={`Campaign Queue — ${detailCampaign?.name}`} onClose={() => setDetailCampaign(null)} maxWidth="max-w-3xl">
        {detailCampaign && (
          <div className="space-y-3">
            {detailCampaign.queue && detailCampaign.queue.length > 0 ? (
              <table className="w-full text-xs text-left">
                <thead className="bg-slate-50 dark:bg-slate-800 uppercase text-slate-500">
                  <tr>
                    <th className="px-3 py-2">Lead</th>
                    <th className="px-3 py-2">Queue Status</th>
                    <th className="px-3 py-2">Attempts</th>
                    <th className="px-3 py-2">Notes / Eligibility Reason</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                  {detailCampaign.queue.map((q) => (
                    <tr key={q.id}>
                      <td className="px-3 py-2">
                        <p className="font-semibold">{q.lead_name}</p>
                        <p className="text-slate-500">{q.phone_number}</p>
                      </td>
                      <td className="px-3 py-2"><StatusBadge status={q.queue_status} /></td>
                      <td className="px-3 py-2">{q.attempts}</td>
                      <td className="px-3 py-2 text-slate-500">{q.last_error || 'Ready'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <p className="text-sm text-slate-500">No leads queued in this campaign.</p>
            )}
          </div>
        )}
      </Modal>
    </div>
  );
}
