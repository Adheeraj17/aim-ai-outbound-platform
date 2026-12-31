import React, { useEffect, useState } from 'react';
import { CheckCircle2, Plug, RefreshCw, XCircle } from 'lucide-react';
import { apiRequest } from '../api/client';
import { ErrorBanner, LoadingState, StatusBadge } from '../components/UI';
import { IntegrationItem } from '../types';

const CATEGORY_LABELS: Record<string, string> = {
  telephony: '1. Telephony Providers (Indian Outbound Voice)',
  llm: '2. LLM Providers (Alex Conversation Intelligence)',
  stt: '3. Speech-to-Text Providers (Telugu & Indian English)',
  tts: '4. Text-to-Speech Providers (Natural Indian Voice)',
  whatsapp: '5. Optional WhatsApp Messaging (Opt-In Only)',
};

export function IntegrationsPage({ notify }: { notify: (type: 'success' | 'error', msg: string) => void }) {
  const [items, setItems] = useState<IntegrationItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [testingId, setTestingId] = useState<number | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiRequest<IntegrationItem[]>('/api/integrations');
      setItems(res);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load integrations.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const activate = async (id: number) => {
    try {
      await apiRequest(`/api/integrations/${id}`, { method: 'PUT', body: JSON.stringify({ is_active_provider: true }) });
      notify('success', 'Active provider updated.');
      load();
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Could not switch provider.');
    }
  };

  const testConnectivity = async (id: number) => {
    setTestingId(id);
    try {
      const res = await apiRequest<{ test_result: { ok: boolean; message: string } }>(`/api/integrations/${id}/test`, {
        method: 'POST',
      });
      notify(res.test_result.ok ? 'success' : 'error', res.test_result.message);
      load();
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Connectivity test failed.');
    } finally {
      setTestingId(null);
    }
  };

  if (loading) return <LoadingState message="Inspecting provider integrations..." />;
  if (error) return <ErrorBanner message={error} onRetry={load} />;

  const categories = ['telephony', 'llm', 'stt', 'tts', 'whatsapp'];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900 dark:text-white">Provider Integrations</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          API secrets are read strictly from backend environment variables (<code>.env</code>) and never exposed to the browser. Unconfigured providers explicitly report <strong>Integration Not Configured</strong>.
        </p>
      </div>

      {categories.map((cat) => {
        const group = items.filter((i) => i.category === cat);
        if (group.length === 0) return null;
        return (
          <div key={cat} className="space-y-3">
            <h2 className="text-sm font-bold uppercase tracking-wide text-slate-600 dark:text-slate-300">
              {CATEGORY_LABELS[cat] || cat}
            </h2>
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
              {group.map((item) => (
                <div
                  key={item.id}
                  className={`card p-4 flex flex-col justify-between gap-3 ${item.is_active_provider ? 'ring-2 ring-indigo-500/60' : ''}`}
                >
                  <div className="space-y-2">
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <h3 className="text-sm font-semibold text-slate-900 dark:text-white">{item.display_name}</h3>
                        <p className="text-xs text-slate-500">Adapter: <code>{item.provider_name}</code></p>
                      </div>
                      {item.is_active_provider && (
                        <span className="px-2 py-0.5 rounded-full bg-indigo-100 text-indigo-800 dark:bg-indigo-900/50 dark:text-indigo-300 text-[11px] font-semibold">
                          Active
                        </span>
                      )}
                    </div>

                    <div className="flex items-center gap-2 text-xs">
                      {item.is_configured ? (
                        <CheckCircle2 className="w-4 h-4 text-emerald-500 shrink-0" />
                      ) : (
                        <XCircle className="w-4 h-4 text-rose-500 shrink-0" />
                      )}
                      <span className={item.is_configured ? 'text-emerald-700 dark:text-emerald-300 font-medium' : 'text-rose-700 dark:text-rose-300 font-semibold'}>
                        {item.status_label}
                      </span>
                      <StatusBadge status={item.last_test_status} />
                    </div>

                    {item.missing_env_vars.length > 0 && (
                      <div className="p-2.5 rounded-lg bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-900 text-[11px] text-rose-800 dark:text-rose-200">
                        Missing env vars: <code>{item.missing_env_vars.join(', ')}</code>
                      </div>
                    )}

                    {item.last_test_message && (
                      <p className="text-xs text-slate-500 dark:text-slate-400">{item.last_test_message}</p>
                    )}

                    <p className="text-[11px] text-slate-400">
                      Usage: {item.usage_count} calls/requests • Est. Cost: ${item.estimated_cost_usd.toFixed(4)}
                    </p>
                  </div>

                  <div className="flex items-center gap-2 pt-2 border-t border-slate-200 dark:border-slate-800">
                    <button
                      onClick={() => testConnectivity(item.id)}
                      disabled={testingId === item.id}
                      className="btn-secondary text-xs flex-1"
                    >
                      <RefreshCw className={`w-3.5 h-3.5 ${testingId === item.id ? 'animate-spin' : ''}`} />
                      Test Connection
                    </button>
                    {!item.is_active_provider && (
                      <button onClick={() => activate(item.id)} className="btn-primary text-xs">
                        <Plug className="w-3.5 h-3.5" /> Set Active
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>
        );
      })}
    </div>
  );
}
