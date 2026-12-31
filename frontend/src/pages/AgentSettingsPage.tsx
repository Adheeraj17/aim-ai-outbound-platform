import React, { useEffect, useState } from 'react';
import { RotateCcw, Save } from 'lucide-react';
import { apiRequest } from '../api/client';
import { ErrorBanner, LoadingState } from '../components/UI';
import { AgentConfig } from '../types';

export function AgentSettingsPage({ notify }: { notify: (type: 'success' | 'error', msg: string) => void }) {
  const [cfg, setCfg] = useState<AgentConfig | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiRequest<AgentConfig>('/api/agent-settings');
      setCfg(res);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load AI Agent settings.');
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
      const updated = await apiRequest<AgentConfig>('/api/agent-settings', {
        method: 'PUT',
        body: JSON.stringify(cfg),
      });
      setCfg(updated);
      notify('success', 'Alex AI Agent configuration saved.');
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Save failed.');
    } finally {
      setSaving(false);
    }
  };

  const resetPrompt = async () => {
    if (!window.confirm('Reset system prompt back to default AIM COMPUTERS Alex prompt?')) return;
    try {
      const updated = await apiRequest<AgentConfig>('/api/agent-settings/reset-prompt', { method: 'POST' });
      setCfg(updated);
      notify('success', 'Primary system prompt restored to default.');
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Reset failed.');
    }
  };

  if (loading) return <LoadingState message="Loading Alex AI settings..." />;
  if (error) return <ErrorBanner message={error} onRetry={load} />;
  if (!cfg) return null;

  return (
    <form onSubmit={handleSave} className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white">Alex AI Agent Settings</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Configure voice identity, Telugu/English language behavior, speaking speed, interruption handling, and system prompt.
          </p>
        </div>
        <div className="flex gap-2">
          <button type="button" onClick={resetPrompt} className="btn-secondary">
            <RotateCcw className="w-4 h-4" /> Reset Default Prompt
          </button>
          <button type="submit" disabled={saving} className="btn-primary">
            <Save className="w-4 h-4" /> {saving ? 'Saving...' : 'Save Settings'}
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="card p-5 space-y-4">
          <h3 className="text-sm font-semibold text-slate-900 dark:text-white">Voice & Turn-Taking</h3>
          <div>
            <label className="label">Agent Name</label>
            <input className="input" value={cfg.name} onChange={(e) => setCfg({ ...cfg, name: e.target.value })} />
          </div>
          <div>
            <label className="label">Default Language</label>
            <select className="input" value={cfg.default_language} onChange={(e) => setCfg({ ...cfg, default_language: e.target.value })}>
              <option value="Telugu">Telugu</option>
              <option value="English">English</option>
              <option value="Telugu-English">Telugu-English</option>
              <option value="Hindi">Hindi</option>
            </select>
          </div>
          <div>
            <label className="label">Voice Provider</label>
            <select className="input" value={cfg.voice_provider} onChange={(e) => setCfg({ ...cfg, voice_provider: e.target.value })}>
              <option value="sarvam">Sarvam AI Bulbul (Recommended for Telugu)</option>
              <option value="elevenlabs">ElevenLabs Multilingual</option>
              <option value="google">Google Cloud TTS (te-IN / en-IN)</option>
              <option value="mock">Mock / Browser SpeechSynthesis</option>
            </select>
          </div>
          <div>
            <label className="label">Voice ID</label>
            <input className="input" value={cfg.voice_id} onChange={(e) => setCfg({ ...cfg, voice_id: e.target.value })} />
          </div>
          <div>
            <label className="label">Speaking Speed: {cfg.speaking_speed.toFixed(2)}x</label>
            <input
              type="range"
              min={0.7}
              max={1.4}
              step={0.05}
              className="w-full"
              value={cfg.speaking_speed}
              onChange={(e) => setCfg({ ...cfg, speaking_speed: Number(e.target.value) })}
            />
          </div>
          <div>
            <label className="label">Interruption Sensitivity</label>
            <select
              className="input"
              value={cfg.interruption_sensitivity}
              onChange={(e) => setCfg({ ...cfg, interruption_sensitivity: e.target.value as 'low' | 'medium' | 'high' })}
            >
              <option value="low">Low</option>
              <option value="medium">Medium (Natural Turn-Taking)</option>
              <option value="high">High (Immediate Stop on Speech)</option>
            </select>
          </div>
          <div>
            <label className="label">Silence Timeout (seconds)</label>
            <input type="number" min={3} max={30} className="input" value={cfg.silence_timeout_seconds} onChange={(e) => setCfg({ ...cfg, silence_timeout_seconds: Number(e.target.value) })} />
          </div>
          <div className="space-y-2 pt-2 text-sm">
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={cfg.enable_auto_language_detection} onChange={(e) => setCfg({ ...cfg, enable_auto_language_detection: e.target.checked })} />
              Auto-detect customer language
            </label>
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={cfg.enable_whatsapp_offer} onChange={(e) => setCfg({ ...cfg, enable_whatsapp_offer: e.target.checked })} />
              Offer opt-in WhatsApp details
            </label>
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={cfg.enable_recording_consent_prompt} onChange={(e) => setCfg({ ...cfg, enable_recording_consent_prompt: e.target.checked })} />
              Ask recording consent before recording
            </label>
          </div>
        </div>

        <div className="card p-5 lg:col-span-2 flex flex-col">
          <h3 className="text-sm font-semibold text-slate-900 dark:text-white mb-2">Primary Conversation System Prompt</h3>
          <p className="text-xs text-slate-500 mb-3">
            Includes AIM COMPUTERS identity, Telugu & English openings, student/parent/business flows, objection handling, and strict anti-hallucination guardrails.
          </p>
          <textarea
            className="input font-mono text-xs flex-1 min-h-[460px]"
            value={cfg.primary_system_prompt}
            onChange={(e) => setCfg({ ...cfg, primary_system_prompt: e.target.value })}
          />
        </div>
      </div>
    </form>
  );
}
