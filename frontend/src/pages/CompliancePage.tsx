import React, { useEffect, useState } from 'react';
import { Ban, CheckCircle2, Save, ShieldAlert, Trash2, XCircle } from 'lucide-react';
import { apiRequest } from '../api/client';
import { ErrorBanner, LoadingState, StatusBadge } from '../components/UI';
import { ComplianceSettings } from '../types';

interface DncItem {
  id: number;
  phone_number: string;
  reason: string;
  source: string;
  created_by?: string | null;
  created_at: string;
}

export function CompliancePage({
  notify,
  onModeChanged,
}: {
  notify: (type: 'success' | 'error', msg: string) => void;
  onModeChanged: (mode: string) => void;
}) {
  const [cfg, setCfg] = useState<ComplianceSettings | null>(null);
  const [dncList, setDncList] = useState<DncItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const [newDncPhone, setNewDncPhone] = useState('');
  const [newDncReason, setNewDncReason] = useState('');

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const [cRes, dRes] = await Promise.all([
        apiRequest<ComplianceSettings>('/api/compliance/settings'),
        apiRequest<DncItem[]>('/api/compliance/dnc'),
      ]);
      setCfg(cRes);
      setDncList(dRes);
      onModeChanged(cRes.campaign_mode);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load compliance settings.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!cfg) return;
    setSaving(true);
    try {
      const updated = await apiRequest<ComplianceSettings>('/api/compliance/settings', {
        method: 'PUT',
        body: JSON.stringify({
          campaign_mode: cfg.campaign_mode,
          trai_dlt_entity_id: cfg.trai_dlt_entity_id,
          trai_telemarketer_id: cfg.trai_telemarketer_id,
          registered_number_series: cfg.registered_number_series,
          registered_caller_id: cfg.registered_caller_id,
          auto_dialer_declared: cfg.auto_dialer_declared,
          dnd_scrubbing_enabled: cfg.dnd_scrubbing_enabled,
          require_verifiable_consent: cfg.require_verifiable_consent,
          require_recording_consent: cfg.require_recording_consent,
          recording_retention_days: cfg.recording_retention_days,
          lead_data_retention_days: cfg.lead_data_retention_days,
          permitted_start_hour_ist: cfg.permitted_start_hour_ist,
          permitted_end_hour_ist: cfg.permitted_end_hour_ist,
          max_calls_per_lead_per_week: cfg.max_calls_per_lead_per_week,
          ai_disclosure_required: cfg.ai_disclosure_required,
          provider_approval_verified: cfg.provider_approval_verified,
        }),
      });
      setCfg(updated);
      onModeChanged(updated.campaign_mode);
      notify('success', `Compliance settings saved (Mode: ${updated.campaign_mode}).`);
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Could not update compliance settings.');
    } finally {
      setSaving(false);
    }
  };

  const handleAddDnc = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newDncPhone.trim()) return;
    try {
      await apiRequest('/api/compliance/dnc', {
        method: 'POST',
        body: JSON.stringify({ phone_number: newDncPhone.trim(), reason: newDncReason.trim() || 'Manual suppression' }),
      });
      notify('success', `${newDncPhone} permanently added to Do Not Call list.`);
      setNewDncPhone('');
      setNewDncReason('');
      load();
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Failed to add DNC entry.');
    }
  };

  const runRetentionCleanup = async () => {
    try {
      const res = await apiRequest<{ recordings_purged: number }>('/api/compliance/retention-cleanup', { method: 'POST' });
      notify('success', `Retention cleanup complete. Expired recordings purged: ${res.recordings_purged}.`);
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Cleanup failed.');
    }
  };

  if (loading) return <LoadingState message="Loading Indian TRAI compliance controls..." />;
  if (error) return <ErrorBanner message={error} onRetry={load} />;
  if (!cfg) return null;

  return (
    <div className="space-y-6">
      <div className="rounded-xl border border-amber-300 dark:border-amber-800 bg-amber-50 dark:bg-amber-950/40 p-4 flex items-start gap-3">
        <ShieldAlert className="w-5 h-5 text-amber-600 shrink-0 mt-0.5" />
        <div className="text-sm text-amber-900 dark:text-amber-100">
          <p className="font-semibold">Indian Telecom Regulatory Compliance (TRAI / DoT / DLT / DND)</p>
          <p className="text-xs mt-1">
            Do NOT use ordinary personal 10-digit SIM numbers for promotional telemarketing. Default campaign mode is <strong>TEST_DISABLED</strong>.
            You may switch to <strong>TEST_MOCK_ONLY</strong> for safe local testing, and <strong>PRODUCTION_ENABLED</strong> is unlocked only after all 7 TRAI/DLT &amp; provider checks pass.
          </p>
        </div>
      </div>

      {/* 7-Point Readiness Checklist */}
      <div className="card p-5">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-base font-semibold text-slate-900 dark:text-white">Production Readiness Checklist</h2>
          <StatusBadge status={cfg.campaign_mode} />
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {cfg.readiness.checks.map((chk) => (
            <div key={chk.key} className="p-3 rounded-lg border border-slate-200 dark:border-slate-800 flex items-start gap-2.5 text-xs">
              {chk.passed ? (
                <CheckCircle2 className="w-4 h-4 text-emerald-500 shrink-0 mt-0.5" />
              ) : (
                <XCircle className="w-4 h-4 text-rose-500 shrink-0 mt-0.5" />
              )}
              <div>
                <p className="font-semibold text-slate-800 dark:text-slate-200">{chk.label}</p>
                <p className="text-slate-500">{chk.detail}</p>
              </div>
            </div>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Compliance Configuration Form */}
        <form onSubmit={handleSave} className="card p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-base font-semibold">TRAI &amp; Consent Controls</h3>
            <button type="submit" disabled={saving} className="btn-primary text-xs">
              <Save className="w-3.5 h-3.5" /> {saving ? 'Saving...' : 'Save Settings'}
            </button>
          </div>

          <div>
            <label className="label">Campaign Execution Mode</label>
            <select
              className="input"
              value={cfg.campaign_mode}
              onChange={(e) => setCfg({ ...cfg, campaign_mode: e.target.value as ComplianceSettings['campaign_mode'] })}
            >
              <option value="TEST_DISABLED">TEST_DISABLED (Default — All Campaigns Blocked)</option>
              <option value="TEST_MOCK_ONLY">TEST_MOCK_ONLY (Allow Safe Mock Test Campaigns)</option>
              <option value="PRODUCTION_ENABLED">PRODUCTION_ENABLED (Requires All 7 TRAI Checks)</option>
            </select>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="label">TRAI DLT Entity ID</label>
              <input className="input" value={cfg.trai_dlt_entity_id || ''} onChange={(e) => setCfg({ ...cfg, trai_dlt_entity_id: e.target.value })} placeholder="e.g., 1201XXXXXXXXXXXXXXX" />
            </div>
            <div>
              <label className="label">Telemarketer (TM) ID</label>
              <input className="input" value={cfg.trai_telemarketer_id || ''} onChange={(e) => setCfg({ ...cfg, trai_telemarketer_id: e.target.value })} placeholder="Registered TM ID" />
            </div>
            <div>
              <label className="label">Commercial Number Series</label>
              <select
                className="input"
                value={cfg.registered_number_series}
                onChange={(e) => setCfg({ ...cfg, registered_number_series: e.target.value as ComplianceSettings['registered_number_series'] })}
              >
                <option value="unregistered">Unregistered (Blocked in Prod)</option>
                <option value="140_series">140 Series (Promotional)</option>
                <option value="1600_series">1600 Series (Transactional / Service)</option>
              </select>
            </div>
            <div>
              <label className="label">Registered Caller ID</label>
              <input className="input" value={cfg.registered_caller_id || ''} onChange={(e) => setCfg({ ...cfg, registered_caller_id: e.target.value })} placeholder="e.g., 1409XXXXXX" />
            </div>
            <div>
              <label className="label">Calling Window Start (IST)</label>
              <input type="number" min={9} max={20} className="input" value={cfg.permitted_start_hour_ist} onChange={(e) => setCfg({ ...cfg, permitted_start_hour_ist: Number(e.target.value) })} />
            </div>
            <div>
              <label className="label">Calling Window End (IST)</label>
              <input type="number" min={10} max={21} className="input" value={cfg.permitted_end_hour_ist} onChange={(e) => setCfg({ ...cfg, permitted_end_hour_ist: Number(e.target.value) })} />
            </div>
            <div>
              <label className="label">Max Calls / Lead / Week</label>
              <input type="number" min={1} max={7} className="input" value={cfg.max_calls_per_lead_per_week} onChange={(e) => setCfg({ ...cfg, max_calls_per_lead_per_week: Number(e.target.value) })} />
            </div>
            <div>
              <label className="label">Recording Retention (Days)</label>
              <input type="number" min={7} max={365} className="input" value={cfg.recording_retention_days} onChange={(e) => setCfg({ ...cfg, recording_retention_days: Number(e.target.value) })} />
            </div>
          </div>

          <div className="space-y-2 text-xs pt-2">
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={cfg.auto_dialer_declared} onChange={(e) => setCfg({ ...cfg, auto_dialer_declared: e.target.checked })} />
              Auto-dialer / AI voice calling declared to Indian Access Provider
            </label>
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={cfg.provider_approval_verified} onChange={(e) => setCfg({ ...cfg, provider_approval_verified: e.target.checked })} />
              Telephony provider (Exotel / Plivo) account approved &amp; verified
            </label>
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={cfg.dnd_scrubbing_enabled} onChange={(e) => setCfg({ ...cfg, dnd_scrubbing_enabled: e.target.checked })} />
              Enforce TRAI DND preference checking before every call
            </label>
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={cfg.require_verifiable_consent} onChange={(e) => setCfg({ ...cfg, require_verifiable_consent: e.target.checked })} />
              Require verifiable customer consent evidence &amp; timestamp
            </label>
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={cfg.require_recording_consent} onChange={(e) => setCfg({ ...cfg, require_recording_consent: e.target.checked })} />
              Require explicit customer consent before retaining call recordings
            </label>
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={cfg.ai_disclosure_required} onChange={(e) => setCfg({ ...cfg, ai_disclosure_required: e.target.checked })} />
              Mandate honest AI identity disclosure (Alex — AIM COMPUTERS AI Assistant)
            </label>
          </div>

          <div className="pt-3 border-t border-slate-200 dark:border-slate-800">
            <button type="button" onClick={runRetentionCleanup} className="btn-secondary text-xs">
              <Trash2 className="w-3.5 h-3.5" /> Run Recording Retention Cleanup Now
            </button>
          </div>
        </form>

        {/* Permanent Do Not Call Suppression List */}
        <div className="card p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-base font-semibold flex items-center gap-2">
              <Ban className="w-4 h-4 text-rose-500" /> Permanent Do Not Call (DNC) Suppression List ({dncList.length})
            </h3>
          </div>

          <form onSubmit={handleAddDnc} className="flex flex-wrap gap-2">
            <input
              className="input flex-1 min-w-[150px]"
              placeholder="+9198XXXXXXXX"
              value={newDncPhone}
              onChange={(e) => setNewDncPhone(e.target.value)}
              required
            />
            <input
              className="input flex-1 min-w-[160px]"
              placeholder="Suppression reason"
              value={newDncReason}
              onChange={(e) => setNewDncReason(e.target.value)}
            />
            <button type="submit" className="btn-danger text-xs">Suppress</button>
          </form>

          <div className="max-h-96 overflow-y-auto divide-y divide-slate-200 dark:divide-slate-800 text-xs">
            {dncList.length === 0 ? (
              <p className="py-8 text-center text-slate-500">No numbers on the permanent DNC suppression list yet.</p>
            ) : (
              dncList.map((d) => (
                <div key={d.id} className="py-2.5 flex items-center justify-between gap-2">
                  <div>
                    <p className="font-semibold text-slate-900 dark:text-white">{d.phone_number}</p>
                    <p className="text-slate-500">{d.reason}</p>
                  </div>
                  <div className="text-right">
                    <StatusBadge status={d.source} />
                    <p className="text-[11px] text-slate-400 mt-0.5">{d.created_by || 'system'}</p>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
