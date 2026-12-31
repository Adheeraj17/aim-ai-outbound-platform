import React, { useEffect, useState } from 'react';
import { Download, Eye, Search } from 'lucide-react';
import { apiRequest, downloadFile } from '../api/client';
import { EmptyState, ErrorBanner, LoadingState, Modal, StatusBadge } from '../components/UI';
import { CallRecord } from '../types';

const OUTCOMES = [
  'Answered', 'No Answer', 'Busy', 'Failed', 'Interested',
  'Not Interested', 'Callback Requested', 'Visit Requested', 'Wrong Number', 'Opted Out',
];

export function CallHistoryPage({ notify }: { notify: (type: 'success' | 'error', msg: string) => void }) {
  const [calls, setCalls] = useState<CallRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState('');
  const [outcome, setOutcome] = useState('');
  const [language, setLanguage] = useState('');
  const [selectedCall, setSelectedCall] = useState<CallRecord | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const qs = new URLSearchParams();
      if (search) qs.set('search', search);
      if (outcome) qs.set('outcome', outcome);
      if (language) qs.set('language', language);
      const res = await apiRequest<{ items: CallRecord[] }>(`/api/calls?${qs.toString()}`);
      setCalls(res.items);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load call history.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [outcome, language]);

  const openTranscript = async (id: number) => {
    try {
      const detail = await apiRequest<CallRecord>(`/api/calls/${id}`);
      setSelectedCall(detail);
    } catch (e) {
      notify('error', e instanceof Error ? e.message : 'Could not load call transcript.');
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white">Call History & Transcripts</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Full conversation transcripts, AI-generated summaries, customer intents, and consented recordings.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button onClick={() => downloadFile('/api/calls/export?format=csv', 'aim_call_history.csv')} className="btn-secondary">
            <Download className="w-4 h-4" /> Export CSV
          </button>
          <button onClick={() => downloadFile('/api/calls/export?format=xlsx', 'aim_call_history.xlsx')} className="btn-secondary">
            <Download className="w-4 h-4" /> Export Excel
          </button>
        </div>
      </div>

      <div className="card p-4 grid grid-cols-1 sm:grid-cols-4 gap-3">
        <div className="sm:col-span-2 relative">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            className="input pl-9"
            placeholder="Search by customer, phone, or summary..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && load()}
          />
        </div>
        <select className="input" value={outcome} onChange={(e) => setOutcome(e.target.value)}>
          <option value="">All Outcomes</option>
          {OUTCOMES.map((o) => <option key={o} value={o}>{o}</option>)}
        </select>
        <div className="flex gap-2">
          <select className="input" value={language} onChange={(e) => setLanguage(e.target.value)}>
            <option value="">All Languages</option>
            <option value="Telugu">Telugu</option>
            <option value="English">English</option>
            <option value="Telugu-English">Telugu-English</option>
            <option value="Hindi">Hindi</option>
          </select>
          <button onClick={load} className="btn-primary px-3">Go</button>
        </div>
      </div>

      {loading ? (
        <LoadingState message="Loading call history..." />
      ) : error ? (
        <ErrorBanner message={error} onRetry={load} />
      ) : calls.length === 0 ? (
        <EmptyState title="No call records yet" description="Completed and active AI calls will appear here with full transcripts and summaries." />
      ) : (
        <div className="card overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 dark:bg-slate-800/70 text-xs uppercase text-slate-500 dark:text-slate-400">
              <tr>
                <th className="px-4 py-3">Customer</th>
                <th className="px-4 py-3">Call Status</th>
                <th className="px-4 py-3">Duration</th>
                <th className="px-4 py-3">Interest / Outcome</th>
                <th className="px-4 py-3">Callback / Consultation</th>
                <th className="px-4 py-3">Transcript Summary</th>
                <th className="px-4 py-3 text-right">Transcript</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {calls.map((c) => (
                <tr key={c.id} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                  <td className="px-4 py-3">
                    <p className="font-semibold text-slate-900 dark:text-white">{c.lead_name}</p>
                    <p className="text-xs text-slate-500">{c.phone_number} • {c.detected_language}</p>
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge status={c.call_status} />
                    <span className={`block mt-1 w-fit text-[10px] font-semibold px-1.5 py-0.5 rounded ${c.is_test_call ? 'bg-amber-100 text-amber-800' : 'bg-emerald-100 text-emerald-800'}`}>
                      {c.is_test_call ? 'TEST / MOCK' : c.provider_name.toUpperCase()}
                    </span>
                  </td>
                  <td className="px-4 py-3">{c.duration_seconds}s</td>
                  <td className="px-4 py-3">
                    <StatusBadge status={c.outcome || c.call_status} />
                    <p className="text-xs text-slate-500 mt-1 capitalize">Interest: {c.interest_level}</p>
                  </td>
                  <td className="px-4 py-3 text-xs space-y-1">
                    <div>Callback: <strong className={c.callback_required ? 'text-amber-600' : 'text-slate-400'}>{c.callback_required ? 'Yes' : 'No'}</strong></div>
                    <div>Consultation: <strong className={c.consultation_required ? 'text-emerald-600' : 'text-slate-400'}>{c.consultation_required ? 'Yes' : 'No'}</strong></div>
                  </td>
                  <td className="px-4 py-3 max-w-xs">
                    <p className="text-xs text-slate-600 dark:text-slate-300 line-clamp-2">{c.summary || 'In progress...'}</p>
                  </td>
                  <td className="px-4 py-3 text-right">
                    <button onClick={() => openTranscript(c.id)} className="btn-secondary text-xs">
                      <Eye className="w-3.5 h-3.5" /> View
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Transcript & Recording Modal */}
      <Modal open={!!selectedCall} title={`Call #${selectedCall?.id} — ${selectedCall?.lead_name}`} onClose={() => setSelectedCall(null)} maxWidth="max-w-3xl">
        {selectedCall && (
          <div className="space-y-4">
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs bg-slate-50 dark:bg-slate-800/60 p-3.5 rounded-xl">
              <div><span className="text-slate-500 block">Phone</span><strong>{selectedCall.phone_number}</strong></div>
              <div><span className="text-slate-500 block">Outcome</span><StatusBadge status={selectedCall.outcome || selectedCall.call_status} /></div>
              <div><span className="text-slate-500 block">Language</span><strong>{selectedCall.detected_language}</strong></div>
              <div><span className="text-slate-500 block">Duration</span><strong>{selectedCall.duration_seconds}s</strong></div>
            </div>

            {selectedCall.summary && (
              <div className="p-3.5 rounded-xl bg-indigo-50/70 dark:bg-indigo-950/40 border border-indigo-200 dark:border-indigo-800 text-sm">
                <p className="text-xs font-semibold uppercase text-indigo-700 dark:text-indigo-300 mb-1">AI Call Summary</p>
                <p>{selectedCall.summary}</p>
              </div>
            )}

            {selectedCall.recording_consent_granted && selectedCall.recording_url ? (
              <div className="p-3 rounded-xl border border-slate-200 dark:border-slate-800">
                <p className="text-xs font-semibold mb-2">Consented Call Recording</p>
                <audio controls src={selectedCall.recording_url} className="w-full" />
              </div>
            ) : (
              <p className="text-xs text-slate-500 italic">
                No recording stored (recordings are only retained when legally permitted and customer recording consent is granted).
              </p>
            )}

            <div>
              <h4 className="text-sm font-semibold mb-2">Conversation Transcript</h4>
              <div className="space-y-2 max-h-80 overflow-y-auto pr-1">
                {(selectedCall.transcript || []).map((t, i) => (
                  <div key={i} className={`p-3 rounded-lg text-sm ${t.role === 'assistant' ? 'bg-slate-100 dark:bg-slate-800' : 'bg-indigo-50 dark:bg-indigo-950/50'}`}>
                    <div className="flex justify-between text-xs text-slate-500 mb-1">
                      <span className="font-semibold capitalize">{t.role === 'assistant' ? 'Alex (AI)' : t.role}</span>
                      <span>{t.intent || ''} {t.interrupted ? '(Interrupted)' : ''}</span>
                    </div>
                    <p>{t.text}</p>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
