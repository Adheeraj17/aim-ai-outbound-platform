import React, { useEffect, useState } from 'react';
import {
  Clock,
  Hand,
  MessageSquare,
  Mic,
  MicOff,
  Pause,
  PhoneCall,
  PhoneOff,
  Play,
  Send,
  Volume2,
  VolumeX,
} from 'lucide-react';
import { apiRequest } from '../api/client';
import { StatusBadge } from '../components/UI';
import { CallRecord, Lead, TranscriptTurn } from '../types';

const FIVE_PHASES = [
  { id: 1, label: 'Phase 1: Intro & Hook', keys: ['phase_1a_greet', 'phase_1b_hook'] },
  { id: 2, label: 'Phase 2: Discovery', keys: ['phase_2_edu_1', 'phase_2_edu_2', 'phase_2_biz'] },
  { id: 3, label: 'Phase 3: Pitch', keys: ['phase_3_pitch'] },
  { id: 4, label: 'Phase 4: Closing & CTA', keys: ['phase_4_cta'] },
  { id: 5, label: 'Phase 5: Objections / Wrap-up', keys: ['phase_5_objection', 'phase_5_wrapup'] },
];

export function AICallingPage({ notify }: { notify: (type: 'success' | 'error', msg: string) => void }) {
  const [leads, setLeads] = useState<Lead[]>([]);
  const [activeCalls, setActiveCalls] = useState<CallRecord[]>([]);
  const [selectedLeadId, setSelectedLeadId] = useState<string>('');
  const [quickName, setQuickName] = useState('');
  const [quickPhone, setQuickPhone] = useState('');
  const [quickLang, setQuickLang] = useState('Telugu');
  const [quickBusy, setQuickBusy] = useState(false);
  const [lastQuickUrl, setLastQuickUrl] = useState<string | null>(null);
  const [executionMode, setExecutionMode] = useState<'test_mock' | 'production'>('test_mock');
  const [ignoreHours, setIgnoreHours] = useState(true);

  const [currentCallId, setCurrentCallId] = useState<number | null>(null);
  const [isPaused, setIsPaused] = useState(false);
  const [currentPhase, setCurrentPhase] = useState<string>('phase_1a_greet');
  const [phaseLabel, setPhaseLabel] = useState<string>('Phase 1: Introduction (Confirm Name)');
  const [isTestCall, setIsTestCall] = useState(true);
  const [transcript, setTranscript] = useState<TranscriptTurn[]>([]);
  const [detectedLang, setDetectedLang] = useState('English');
  const [lastNlu, setLastNlu] = useState<Record<string, unknown> | null>(null);
  const [summary, setSummary] = useState<Record<string, unknown> | null>(null);

  const [customerInput, setCustomerInput] = useState('');
  const [busy, setBusy] = useState(false);
  const [voiceEnabled, setVoiceEnabled] = useState(true);
  const [listening, setListening] = useState(false);
  const [silenceCount, setSilenceCount] = useState(0);

  const loadData = async () => {
    try {
      const [leadRes, activeRes] = await Promise.all([
        apiRequest<{ items: Lead[] }>('/api/leads?limit=200'),
        apiRequest<CallRecord[]>('/api/calling/active'),
      ]);
      setLeads(leadRes.items);
      setActiveCalls(activeRes);
    } catch (e) {
      notify('error', e instanceof Error ? e.message : 'Failed to load calling workbench.');
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const speakText = async (text: string, language: string) => {
    if (!voiceEnabled || isPaused) return;
    try {
      const tts = await apiRequest<{ audio_base64?: string | null; mime_type?: string }>('/api/calling/voice/synthesize', {
        method: 'POST',
        body: JSON.stringify({ text, language, speaking_speed: 1.0 }),
      });
      if (tts.audio_base64) {
        const audio = new Audio(`data:${tts.mime_type || 'audio/wav'};base64,${tts.audio_base64}`);
        audio.play().catch(() => {});
        return;
      }
    } catch {
      // Browser SpeechSynthesis preview fallback
    }
    if ('speechSynthesis' in window) {
      window.speechSynthesis.cancel();
      const utter = new SpeechSynthesisUtterance(text);
      utter.lang = language === 'English' ? 'en-IN' : 'te-IN';
      utter.rate = 0.98;
      window.speechSynthesis.speak(utter);
    }
  };

  const stopSpeech = () => {
    if ('speechSynthesis' in window) {
      window.speechSynthesis.cancel();
    }
  };

  const handleQuickWhatsAppCall = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!quickName.trim() || !quickPhone.trim()) {
      notify('error', 'Enter customer name and phone number.');
      return;
    }
    setQuickBusy(true);
    try {
      const res = await apiRequest<{ lead: Lead; talk_token: string; talk_path: string }>('/api/leads/quick-call-link', {
        method: 'POST',
        body: JSON.stringify({
          full_name: quickName.trim(),
          phone_number: quickPhone.trim(),
          preferred_language: quickLang,
          customer_type: 'Education Lead',
          consent_status: 'verified',
        }),
      });
      const liveUrl = `${window.location.origin}${res.talk_path}`;
      setLastQuickUrl(liveUrl);
      const digits = res.lead.phone_number.replace(/[^\d]/g, '');
      const waText = `నమస్కారం ${res.lead.full_name} గారు! AIM COMPUTERS AI Assistant అలెక్స్ (Alex) తో నేరుగా మాట్లాడటానికి ఈ లింక్ క్లిక్ చేయండి: ${liveUrl}`;
      window.open(`https://wa.me/${digits}?text=${encodeURIComponent(waText)}`, '_blank', 'noopener,noreferrer');
      notify('success', `WhatsApp opened for ${res.lead.full_name} (${res.lead.phone_number}) with live Alex call link!`);
      setSelectedLeadId(String(res.lead.id));
      loadData();
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Could not create call link.');
    } finally {
      setQuickBusy(false);
    }
  };

  const openWhatsAppForSelected = (sel: Lead) => {
    if (!sel.talk_token) return;
    const liveUrl = `${window.location.origin}/talk/${sel.talk_token}`;
    const digits = sel.phone_number.replace(/[^\d]/g, '');
    const waText = `నమస్కారం ${sel.full_name} గారు! AIM COMPUTERS AI Assistant అలెక్స్ (Alex) తో నేరుగా మాట్లాడటానికి ఈ లింక్ క్లిక్ చేయండి: ${liveUrl}`;
    window.open(`https://wa.me/${digits}?text=${encodeURIComponent(waText)}`, '_blank', 'noopener,noreferrer');
    notify('success', `WhatsApp opened for ${sel.full_name} with live Alex call link!`);
  };

  const handleStartCall = async () => {
    if (!selectedLeadId) {
      notify('error', 'Select an eligible customer lead first.');
      return;
    }
    setBusy(true);
    setSummary(null);
    setIsPaused(false);
    setSilenceCount(0);
    try {
      const res = await apiRequest<{
        call_record_id: number;
        is_test_call: boolean;
        opening_message: string;
        message: string;
      }>('/api/calling/initiate', {
        method: 'POST',
        body: JSON.stringify({
          lead_id: Number(selectedLeadId),
          execution_mode: executionMode,
          ignore_calling_hours: ignoreHours,
        }),
      });
      setCurrentCallId(res.call_record_id);
      setIsTestCall(res.is_test_call);
      setCurrentPhase('phase_1a_greet');
      setPhaseLabel('Phase 1: Introduction (Confirm Name)');
      const selectedLead = leads.find((l) => l.id === Number(selectedLeadId));
      const lang = selectedLead?.preferred_language || 'English';
      setDetectedLang(lang);
      setTranscript([
        {
          role: 'assistant',
          text: res.opening_message,
          language: lang,
          phase: 'phase_1a_greet',
          timestamp: new Date().toISOString(),
        },
      ]);
      notify('success', res.message);
      speakText(res.opening_message, lang);
      loadData();
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Call initiation blocked.');
    } finally {
      setBusy(false);
    }
  };

  const sendTurn = async (text: string, interrupted = false) => {
    if (!currentCallId || !text.trim() || isPaused) return;
    stopSpeech();
    setBusy(true);
    setSilenceCount(0);
    const trimmed = text.trim();
    setCustomerInput('');
    setTranscript((prev) => [
      ...prev,
      { role: 'customer', text: trimmed, interrupted, timestamp: new Date().toISOString() },
    ]);
    try {
      const res = await apiRequest<{
        reply_text: string;
        detected_language: string;
        current_phase?: string;
        phase_label?: string;
        nlu: Record<string, unknown>;
        should_end_call: boolean;
        final_summary?: Record<string, unknown>;
      }>(`/api/calling/${currentCallId}/turn`, {
        method: 'POST',
        body: JSON.stringify({ customer_text: trimmed, interrupted_agent: interrupted }),
      });
      setDetectedLang(res.detected_language);
      if (res.current_phase) setCurrentPhase(res.current_phase);
      if (res.phase_label) setPhaseLabel(res.phase_label);
      setLastNlu(res.nlu);
      setTranscript((prev) => [
        ...prev,
        {
          role: 'assistant',
          text: res.reply_text,
          language: res.detected_language,
          phase: res.current_phase,
          intent: String(res.nlu.primary_intent || ''),
          timestamp: new Date().toISOString(),
        },
      ]);
      speakText(res.reply_text, res.detected_language);
      if (res.should_end_call) {
        setSummary(res.final_summary || { outcome: 'Completed' });
        setCurrentCallId(null);
        loadData();
      }
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Turn processing failed.');
    } finally {
      setBusy(false);
    }
  };

  const handleSilenceTest = async () => {
    if (!currentCallId || isPaused) return;
    const next = silenceCount + 1;
    setSilenceCount(next);
    try {
      const res = await apiRequest<{
        reply_text: string;
        should_end_call: boolean;
        language: string;
        final_summary?: Record<string, unknown>;
      }>(`/api/calling/${currentCallId}/silence`, {
        method: 'POST',
        body: JSON.stringify({ consecutive_silences: next }),
      });
      setTranscript((prev) => [
        ...prev,
        { role: 'system', text: `[Silence #${next} detected — NOT treated as consent]`, timestamp: new Date().toISOString() },
        { role: 'assistant', text: res.reply_text, language: res.language, timestamp: new Date().toISOString() },
      ]);
      speakText(res.reply_text, res.language);
      if (res.should_end_call) {
        setSummary(res.final_summary || { outcome: 'Completed' });
        setCurrentCallId(null);
        loadData();
      }
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Silence event failed.');
    }
  };

  const handleEndCall = async () => {
    if (!currentCallId) return;
    stopSpeech();
    setBusy(true);
    try {
      const res = await apiRequest<Record<string, unknown>>(`/api/calling/${currentCallId}/complete`, {
        method: 'POST',
        body: JSON.stringify({ final_status: 'completed' }),
      });
      setSummary(res);
      setCurrentCallId(null);
      setIsPaused(false);
      notify('success', `Call stopped. Outcome: ${String(res.outcome || 'Completed')}`);
      loadData();
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Failed to stop call.');
    } finally {
      setBusy(false);
    }
  };

  const togglePause = () => {
    if (!isPaused) stopSpeech();
    setIsPaused((p) => !p);
  };

  const startBrowserMic = () => {
    const SpeechRec = (window as unknown as { SpeechRecognition?: unknown; webkitSpeechRecognition?: unknown }).SpeechRecognition
      || (window as unknown as { webkitSpeechRecognition?: unknown }).webkitSpeechRecognition;
    if (!SpeechRec) {
      notify('error', 'Browser Speech Recognition is unavailable. Type customer response below.');
      return;
    }
    stopSpeech();
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const rec = new (SpeechRec as any)();
    rec.lang = detectedLang === 'English' ? 'en-IN' : 'te-IN';
    rec.interimResults = false;
    setListening(true);
    rec.onresult = (event: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => {
      const spoken = event.results[0][0].transcript;
      setListening(false);
      sendTurn(spoken, true);
    };
    rec.onerror = () => setListening(false);
    rec.onend = () => setListening(false);
    rec.start();
  };

  const activePhaseNum = FIVE_PHASES.find((p) => p.keys.includes(currentPhase))?.id || 1;

  const quickCustomerPrompts = [
    'Yes, speaking!',
    'Yes, I enquired about your computer training programs.',
    'I am looking to upgrade my own skills in Python and Web Development.',
    'Beginner-level training with placement support.',
    'We run a business and need billing and inventory software.',
    'Tomorrow at 11 AM works for me!',
    "I'm busy right now.",
    'Send me details on WhatsApp/Email.',
    'అవును, నేను మాట్లాడుతున్నాను. Python course గురించి తెలుసుకోవాలి.',
  ];

  return (
    <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
      {/* Left: Instant WhatsApp Call + Dialer Controls */}
      <div className="space-y-5">
        {/* Primary 1-Click Call -> WhatsApp Link Card */}
        <form onSubmit={handleQuickWhatsAppCall} className="card p-5 space-y-3 border-emerald-200 dark:border-emerald-900">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-bold text-slate-900 dark:text-white">📞 Quick Call via WhatsApp</h2>
            <span className="text-[11px] font-semibold px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-800 dark:bg-emerald-900/50 dark:text-emerald-300">
              Live Voice Link
            </span>
          </div>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Enter customer name &amp; phone → click <strong>Call</strong> → WhatsApp opens with their personal link; tapping the link connects straight to Alex!
          </p>
          <div className="grid grid-cols-1 gap-2.5">
            <input
              className="input"
              required
              placeholder="Customer Name (e.g., Dheeraj)"
              value={quickName}
              onChange={(e) => setQuickName(e.target.value)}
            />
            <input
              className="input"
              required
              placeholder="Phone Number (e.g., 8897706151)"
              value={quickPhone}
              onChange={(e) => setQuickPhone(e.target.value)}
            />
            <select className="input" value={quickLang} onChange={(e) => setQuickLang(e.target.value)}>
              <option value="Telugu">Telugu</option>
              <option value="Telugu-English">Telugu-English</option>
              <option value="English">English</option>
            </select>
          </div>
          <button
            type="submit"
            disabled={quickBusy}
            className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-sm font-semibold transition-colors disabled:opacity-50"
          >
            <PhoneCall className="w-4 h-4" /> {quickBusy ? 'Preparing Link...' : 'Call — Send Link on WhatsApp'}
          </button>
          {lastQuickUrl && (
            <div className="text-[11px] bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 rounded-lg p-2.5 break-all">
              <span className="font-semibold text-emerald-800 dark:text-emerald-300 block mb-1">Latest Live Call Link:</span>
              <a href={lastQuickUrl} target="_blank" rel="noreferrer" className="text-indigo-600 dark:text-indigo-400 underline">
                {lastQuickUrl}
              </a>
            </div>
          )}
        </form>

        <div className="card p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold text-slate-900 dark:text-white">Call Saved Customer</h2>
            <StatusBadge status={executionMode === 'test_mock' ? 'TEST_MOCK_ONLY' : 'PRODUCTION_ENABLED'} />
          </div>

          <div>
            <label className="label">Select Customer Lead</label>
            <select className="input" value={selectedLeadId} onChange={(e) => setSelectedLeadId(e.target.value)}>
              <option value="">-- Choose a lead --</option>
              {leads.map((l) => (
                <option key={l.id} value={l.id}>
                  {l.full_name} ({l.customer_type}) — {l.phone_number} [{l.status}]
                </option>
              ))}
            </select>
          </div>

          {selectedLeadId && (() => {
            const sel = leads.find((l) => l.id === Number(selectedLeadId));
            if (!sel?.talk_token) return null;
            const liveUrl = `${window.location.origin}/talk/${sel.talk_token}`;
            return (
              <div className="space-y-2">
                <button
                  type="button"
                  onClick={() => openWhatsAppForSelected(sel)}
                  className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-sm font-semibold transition-colors"
                >
                  <PhoneCall className="w-4 h-4" /> Call {sel.full_name} via WhatsApp
                </button>
                <div className="grid grid-cols-2 gap-2">
                  <button
                    type="button"
                    onClick={() => {
                      navigator.clipboard?.writeText(liveUrl);
                      notify('success', `Copied live call link for ${sel.full_name}!`);
                    }}
                    className="btn-secondary text-xs"
                  >
                    Copy Call Link
                  </button>
                  <a
                    href={`/talk/${sel.talk_token}`}
                    target="_blank"
                    rel="noreferrer"
                    className="btn-secondary text-xs"
                  >
                    Preview Call Now
                  </a>
                </div>
              </div>
            );
          })()}

          <div className="pt-3 border-t border-slate-200 dark:border-slate-800 space-y-3">
            <p className="text-xs font-semibold text-slate-500">Internal Test Console / Telephony Mode</p>
            <select className="input" value={executionMode} onChange={(e) => setExecutionMode(e.target.value as 'test_mock' | 'production')}>
              <option value="test_mock">Test / Mock Telephony (Internal Console)</option>
              <option value="production">Production Telephony (Requires TRAI/DLT + Provider)</option>
            </select>
            <label className="flex items-center gap-2 text-xs text-slate-600 dark:text-slate-300">
              <input type="checkbox" checked={ignoreHours} onChange={(e) => setIgnoreHours(e.target.checked)} />
              Override IST calling hours window (dev test mode only)
            </label>
            <button onClick={handleStartCall} disabled={busy || !selectedLeadId || !!currentCallId} className="btn-secondary w-full py-2">
              <PhoneCall className="w-4 h-4" /> Test in Internal Console
            </button>
          </div>
        </div>

        {/* Ongoing Calls Monitor */}
        <div className="card p-5">
          <h3 className="text-sm font-semibold text-slate-900 dark:text-white mb-3">
            Ongoing Calls ({activeCalls.length})
          </h3>
          {activeCalls.length === 0 ? (
            <p className="text-xs text-slate-500">No calls currently in progress.</p>
          ) : (
            <div className="space-y-2">
              {activeCalls.map((c) => (
                <div key={c.id} className="p-3 rounded-lg border border-slate-200 dark:border-slate-800 text-xs">
                  <div className="flex justify-between items-center">
                    <span className="font-semibold">{c.lead_name}</span>
                    <StatusBadge status={c.call_status} />
                  </div>
                  <p className="text-slate-500 mt-1">{c.phone_number} • {c.is_test_call ? 'TEST CALL' : c.provider_name}</p>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Right: 5-Phase Interactive Live Call Console */}
      <div className="lg:col-span-2 card flex flex-col min-h-[600px]">
        <div className="px-5 py-4 border-b border-slate-200 dark:border-slate-800 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h3 className="text-base font-semibold text-slate-900 dark:text-white flex items-center gap-2">
                Alex Outbound Calling Console
                {currentCallId && (
                  <span className="px-2 py-0.5 text-xs rounded-full bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-300">
                    {isTestCall ? 'TEST / MOCK' : 'LIVE'} #{currentCallId} {isPaused ? '• PAUSED' : ''}
                  </span>
                )}
              </h3>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Language: <strong>{detectedLang}</strong> • Active Stage: <strong>{phaseLabel}</strong>
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <button onClick={() => { setVoiceEnabled(!voiceEnabled); if (voiceEnabled) stopSpeech(); }} className="btn-secondary text-xs">
                {voiceEnabled ? <Volume2 className="w-4 h-4" /> : <VolumeX className="w-4 h-4" />}
                {voiceEnabled ? 'Voice On' : 'Muted'}
              </button>
              {currentCallId && (
                <>
                  <button onClick={togglePause} className="btn-secondary text-xs">
                    {isPaused ? <Play className="w-4 h-4 text-emerald-600" /> : <Pause className="w-4 h-4 text-amber-600" />}
                    {isPaused ? 'Resume' : 'Pause'}
                  </button>
                  <button onClick={stopSpeech} className="btn-secondary text-xs" title="Stop Alex speaking">
                    <Hand className="w-4 h-4 text-amber-600" /> Interrupt
                  </button>
                  <button onClick={handleSilenceTest} className="btn-secondary text-xs">
                    <Clock className="w-4 h-4" /> Silence
                  </button>
                  <button onClick={handleEndCall} className="btn-danger text-xs">
                    <PhoneOff className="w-4 h-4" /> Stop Call
                  </button>
                </>
              )}
            </div>
          </div>

          {/* 5-Phase Script Progress Bar */}
          <div className="grid grid-cols-5 gap-1.5">
            {FIVE_PHASES.map((p) => {
              const isCurrent = currentCallId !== null && activePhaseNum === p.id;
              const isDone = currentCallId !== null && activePhaseNum > p.id;
              return (
                <div
                  key={p.id}
                  className={`px-2 py-1.5 rounded-lg text-[10px] font-semibold text-center border transition-colors ${
                    isCurrent
                      ? 'bg-indigo-600 text-white border-indigo-600'
                      : isDone
                      ? 'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/40 dark:text-emerald-300 dark:border-emerald-800'
                      : 'bg-slate-50 text-slate-500 border-slate-200 dark:bg-slate-800/60 dark:text-slate-400 dark:border-slate-700'
                  }`}
                >
                  {p.label}
                </div>
              );
            })}
          </div>
        </div>

        {/* Transcript Stream */}
        <div className="flex-1 p-5 space-y-3 overflow-y-auto max-h-[390px]">
          {transcript.length === 0 ? (
            <div className="h-full flex flex-col items-center justify-center text-center text-slate-400 py-12">
              <MessageSquare className="w-10 h-10 mb-2 opacity-40" />
              <p className="text-sm font-medium text-slate-600 dark:text-slate-300">Ready to run AIM Computers 5-Phase Script</p>
              <p className="text-xs max-w-md mt-1">
                Alex begins with Phase 1 ("Hello! Am I speaking with [Customer Name]?"), waits for the customer, and guides them through Discovery, Pitch, Free Consultation CTA, and Objection Handling.
              </p>
            </div>
          ) : (
            transcript.map((t, idx) => (
              <div
                key={idx}
                className={`flex flex-col ${
                  t.role === 'assistant' ? 'items-start' : t.role === 'customer' ? 'items-end' : 'items-center'
                }`}
              >
                <div
                  className={`max-w-[85%] rounded-2xl px-4 py-2.5 text-sm ${
                    t.role === 'assistant'
                      ? 'bg-indigo-50 dark:bg-indigo-950/60 text-slate-900 dark:text-slate-100 border border-indigo-200/70 dark:border-indigo-800'
                      : t.role === 'customer'
                      ? 'bg-indigo-600 text-white'
                      : 'bg-slate-100 dark:bg-slate-800 text-slate-500 text-xs italic'
                  }`}
                >
                  <p className="text-[11px] font-semibold opacity-75 mb-0.5">
                    {t.role === 'assistant' ? 'Alex (AIM Computers)' : t.role === 'customer' ? 'Customer' : 'System'}
                    {t.phase ? ` • ${t.phase}` : ''}
                    {t.interrupted ? ' • Interrupted' : ''}
                  </p>
                  <p className="whitespace-pre-wrap">{t.text}</p>
                </div>
              </div>
            ))
          )}
        </div>

        {lastNlu && currentCallId && (
          <div className="px-5 py-2 bg-slate-50 dark:bg-slate-800/50 border-t border-slate-200 dark:border-slate-800 text-xs flex flex-wrap gap-3 text-slate-600 dark:text-slate-300">
            <span>Intent: <strong>{String(lastNlu.primary_intent)}</strong></span>
            <span>Sentiment: <strong>{String(lastNlu.sentiment)}</strong></span>
            {Boolean(lastNlu.lead_category) && <span>Category: <strong>{String(lastNlu.lead_category)}</strong></span>}
            {Boolean(lastNlu.detected_course) && <span>Topic: <strong>{String(lastNlu.detected_course)}</strong></span>}
          </div>
        )}

        {summary && (
          <div className="mx-5 my-3 p-4 rounded-xl bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 text-xs text-emerald-900 dark:text-emerald-100">
            <p className="font-semibold text-sm mb-1">Call Completed — Outcome: {String(summary.outcome)}</p>
            <p>{String(summary.summary || '')}</p>
          </div>
        )}

        {/* Quick Customer Replies & Input */}
        <div className="p-4 border-t border-slate-200 dark:border-slate-800 space-y-3">
          {currentCallId && !isPaused && (
            <div className="flex flex-wrap gap-1.5">
              {quickCustomerPrompts.map((p, i) => (
                <button
                  key={i}
                  disabled={busy}
                  onClick={() => sendTurn(p)}
                  className="text-[11px] px-2.5 py-1 rounded-full bg-slate-100 dark:bg-slate-800 hover:bg-indigo-100 dark:hover:bg-indigo-900/50 text-slate-700 dark:text-slate-300 transition-colors"
                >
                  {p}
                </button>
              ))}
            </div>
          )}

          <form
            onSubmit={(e) => {
              e.preventDefault();
              sendTurn(customerInput);
            }}
            className="flex items-center gap-2"
          >
            <button
              type="button"
              disabled={!currentCallId || busy || isPaused}
              onClick={startBrowserMic}
              className={`btn-secondary px-3 ${listening ? 'border-rose-500 text-rose-600' : ''}`}
              title="Speak using browser microphone"
            >
              {listening ? <MicOff className="w-4 h-4 animate-pulse" /> : <Mic className="w-4 h-4" />}
            </button>
            <input
              className="input flex-1"
              disabled={!currentCallId || busy || isPaused}
              placeholder={
                isPaused
                  ? 'Call paused — click Resume to continue...'
                  : currentCallId
                  ? 'Type or speak customer response (English, Telugu, or Telugu-English)...'
                  : 'Select a customer lead and initiate call to start Phase 1...'
              }
              value={customerInput}
              onChange={(e) => setCustomerInput(e.target.value)}
            />
            <button type="submit" disabled={!currentCallId || busy || isPaused || !customerInput.trim()} className="btn-primary">
              <Send className="w-4 h-4" /> Send
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
