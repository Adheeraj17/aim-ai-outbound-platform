import React, { useEffect, useRef, useState } from 'react';
import { Hand, Keyboard, Mic, MicOff, Phone, PhoneOff, Send, Volume2 } from 'lucide-react';

type VisualMode = 'ringing' | 'speaking' | 'listening' | 'thinking' | 'idle';

interface CustomerInfo {
  id: number;
  name: string;
  customer_type: string;
  preferred_language: string;
  interested_course?: string | null;
}

export function PublicTalkPage({ token }: { token: string }) {
  const [customer, setCustomer] = useState<CustomerInfo | null>(null);
  const [language, setLanguage] = useState<'Telugu' | 'Telugu-English' | 'English'>('Telugu');
  const [loadError, setLoadError] = useState<string | null>(null);

  const [callActive, setCallActive] = useState(false);
  const [callEnded, setCallEnded] = useState(false);
  const [isMuted, setIsMuted] = useState(false);
  const [visualMode, setVisualMode] = useState<VisualMode>('ringing');
  const [hearingVoice, setHearingVoice] = useState(false);
  const [statusLabel, setStatusLabel] = useState('లోడ్ అవుతోంది...');
  const [micHint, setMicHint] = useState<string | null>(null);
  const [liveUserCaption, setLiveUserCaption] = useState('');
  const [liveAlexCaption, setLiveAlexCaption] = useState('');
  const [timerText, setTimerText] = useState('ఇన్‌కమింగ్ కాల్...');
  const [bookingBadge, setBookingBadge] = useState<string | null>(null);
  const [showKeyboard, setShowKeyboard] = useState(false);
  const [typedText, setTypedText] = useState('');

  // Refs for race-free real-time voice state
  const callIdRef = useRef<number | null>(null);
  const callActiveRef = useRef(false);
  const isMutedRef = useRef(false);
  const isAiSpeakingRef = useRef(false);
  const isProcessingRef = useRef(false);
  const isListeningRef = useRef(false);
  const lastAiTextRef = useRef('');
  const langRef = useRef<'Telugu' | 'Telugu-English' | 'English'>('Telugu');
  const audioSeqRef = useRef(0);
  const recSessionIdRef = useRef(0);
  const sharedAudioRef = useRef<HTMLAudioElement | null>(null);
  const currentUrlRef = useRef<string | null>(null);
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const recognitionRef = useRef<any>(null);
  const capturedTranscriptRef = useRef('');
  const restartTimerRef = useRef<number | null>(null);
  const silenceTimerRef = useRef<number | null>(null);
  const idleNudgeTimerRef = useRef<number | null>(null);
  const idleNudgedRef = useRef(false);
  const timerIntervalRef = useRef<number | null>(null);
  const startMsRef = useRef(0);
  const consecutiveErrorsRef = useRef(0);
  const audioCtxRef = useRef<AudioContext | null>(null);
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const wakeLockRef = useRef<any>(null);

  useEffect(() => {
    langRef.current = language;
    // If actively listening and user switches language, restart recognizer immediately in new language
    if (callActiveRef.current && isListeningRef.current && !isAiSpeakingRef.current && !isProcessingRef.current) {
      stopListening();
      window.setTimeout(() => startListeningSession(), 120);
    }
  }, [language]);

  useEffect(() => {
    const loadInfo = async () => {
      try {
        const res = await fetch(`/api/public/talk/${encodeURIComponent(token)}`);
        const data = await res.json();
        if (!res.ok) throw new Error(data.detail || 'Invalid call link');
        setCustomer(data.customer);
        const pref = data.customer.preferred_language;
        if (pref === 'English' || pref === 'Telugu' || pref === 'Telugu-English') {
          setLanguage(pref);
          langRef.current = pref;
        }
        setStatusLabel(`నమస్తే ${data.customer.name} గారు — కాల్ కనెక్ట్ అవుతోంది...`);
        // Auto-connect immediately when opened from WhatsApp link!
        window.setTimeout(() => {
          beginCall(true);
        }, 300);
      } catch (e) {
        setLoadError(e instanceof Error ? e.message : 'ఈ కాల్ లింక్ అందుబాటులో లేదు');
        setTimerText('లింక్ చెల్లదు');
        setStatusLabel('ఈ కాల్ లింక్ అందుబాటులో లేదు');
      }
    };
    loadInfo();
    return () => {
      cleanupAll();
    };
  }, [token]);

  const getSpeechRecLang = (lang: 'Telugu' | 'Telugu-English' | 'English'): string => {
    // te-IN for Telugu; en-IN for English and Telugu-English (Google en-IN excels at Indian English + Tenglish)
    if (lang === 'Telugu') return 'te-IN';
    return 'en-IN';
  };

  const playSoftCue = (freq = 660, durationMs = 65) => {
    try {
      const AC = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
      if (!AC) return;
      if (!audioCtxRef.current) audioCtxRef.current = new AC();
      if (audioCtxRef.current.state === 'suspended') audioCtxRef.current.resume();
      const ctx = audioCtxRef.current;
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = 'sine';
      osc.frequency.value = freq;
      gain.gain.setValueAtTime(0.001, ctx.currentTime);
      gain.gain.exponentialRampToValueAtTime(0.04, ctx.currentTime + 0.015);
      gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + durationMs / 1000);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start();
      osc.stop(ctx.currentTime + durationMs / 1000 + 0.02);
    } catch {
      // ignore
    }
  };

  const stopAudio = () => {
    audioSeqRef.current++;
    isAiSpeakingRef.current = false;
    if (idleNudgeTimerRef.current) clearTimeout(idleNudgeTimerRef.current);
    if (sharedAudioRef.current) {
      try {
        sharedAudioRef.current.onended = null;
        sharedAudioRef.current.onerror = null;
        sharedAudioRef.current.onpause = null;
        sharedAudioRef.current.pause();
      } catch {}
    }
    if (currentUrlRef.current) {
      URL.revokeObjectURL(currentUrlRef.current);
      currentUrlRef.current = null;
    }
    if ('speechSynthesis' in window) {
      window.speechSynthesis.cancel();
    }
  };

  const stopListening = () => {
    recSessionIdRef.current++;
    if (restartTimerRef.current) clearTimeout(restartTimerRef.current);
    if (silenceTimerRef.current) clearTimeout(silenceTimerRef.current);
    if (idleNudgeTimerRef.current) clearTimeout(idleNudgeTimerRef.current);
    setHearingVoice(false);
    isListeningRef.current = false;
    if (recognitionRef.current) {
      const old = recognitionRef.current;
      recognitionRef.current = null;
      try {
        old.onstart = null;
        old.onresult = null;
        old.onerror = null;
        old.onend = null;
        old.abort();
      } catch {}
    }
  };

  const cleanupAll = () => {
    callActiveRef.current = false;
    stopListening();
    stopAudio();
    if (timerIntervalRef.current) clearInterval(timerIntervalRef.current);
    if (wakeLockRef.current) {
      try { wakeLockRef.current.release(); } catch {}
      wakeLockRef.current = null;
    }
  };

  const commitCapturedSpeech = () => {
    const text = capturedTranscriptRef.current.trim();
    capturedTranscriptRef.current = '';
    if (!text) return;
    stopListening();
    handleCustomerSpeech(text, false);
  };

  const interruptAndListenNow = () => {
    if (!callActiveRef.current || isProcessingRef.current) return;
    if (isMutedRef.current) {
      isMutedRef.current = false;
      setIsMuted(false);
    }
    stopAudio();
    stopListening();
    playSoftCue(740, 55);
    setLiveUserCaption('');
    setMicHint(null);
    setVisualMode('listening');
    setStatusLabel(langRef.current === 'English' ? 'Listening... Speak now' : 'వింటున్నాను... మాట్లాడండి');
    window.setTimeout(() => startListeningSession(), 90);
  };

  const startListeningSession = () => {
    if (!callActiveRef.current || isMutedRef.current || isAiSpeakingRef.current || isProcessingRef.current) return;

    const SR = (window as unknown as { SpeechRecognition?: unknown; webkitSpeechRecognition?: unknown }).SpeechRecognition
      || (window as unknown as { webkitSpeechRecognition?: unknown }).webkitSpeechRecognition;

    if (!SR) {
      setVisualMode('idle');
      setStatusLabel('ఈ బ్రౌజర్ మైక్ సపోర్ట్ చేయదు (Chrome వాడండి)');
      setMicHint('Chrome / Edge browser వాడండి లేదా క్రింద Type చేసి మాట్లాడండి.');
      setShowKeyboard(true);
      return;
    }

    // Ensure no stale recognizer is still holding the mic
    stopListening();
    const mySession = ++recSessionIdRef.current;
    capturedTranscriptRef.current = '';
    setLiveUserCaption('');

    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const rec = new (SR as any)();
    rec.lang = getSpeechRecLang(langRef.current);
    rec.continuous = true;
    rec.interimResults = true;
    rec.maxAlternatives = 1;
    recognitionRef.current = rec;

    let finalAccum = '';

    rec.onstart = () => {
      if (mySession !== recSessionIdRef.current) return;
      isListeningRef.current = true;
      consecutiveErrorsRef.current = 0;
      setMicHint(null);
      if (callActiveRef.current && !isAiSpeakingRef.current && !isProcessingRef.current && !isMutedRef.current) {
        setVisualMode('listening');
        setStatusLabel(langRef.current === 'English' ? 'Listening... Speak now' : 'వింటున్నాను... మాట్లాడండి');
      }
    };

    rec.onresult = (event: { resultIndex: number; results: ArrayLike<{ isFinal: boolean; 0: { transcript: string } }> }) => {
      if (mySession !== recSessionIdRef.current) return;
      let interimStr = '';
      for (let i = event.resultIndex; i < event.results.length; i++) {
        const piece = event.results[i][0].transcript;
        if (event.results[i].isFinal) {
          finalAccum = (finalAccum + ' ' + piece).trim();
        } else {
          interimStr = (interimStr + ' ' + piece).trim();
        }
      }
      const combined = (finalAccum + ' ' + interimStr).trim();
      if (combined) {
        capturedTranscriptRef.current = combined;
        setLiveUserCaption(combined);
        setHearingVoice(true);

        // Commit smoothly 1.15s after customer finishes speaking their sentence
        if (silenceTimerRef.current) clearTimeout(silenceTimerRef.current);
        silenceTimerRef.current = window.setTimeout(() => {
          if (mySession === recSessionIdRef.current && capturedTranscriptRef.current.trim().length >= 1) {
            commitCapturedSpeech();
          }
        }, 1150);
      }
    };

    rec.onerror = (event: { error: string }) => {
      if (mySession !== recSessionIdRef.current) return;
      isListeningRef.current = false;
      setHearingVoice(false);
      if (silenceTimerRef.current) clearTimeout(silenceTimerRef.current);

      if (event.error === 'not-allowed' || event.error === 'service-not-allowed') {
        setVisualMode('idle');
        setStatusLabel('మైక్రోఫోన్ అనుమతి ఇవ్వండి (Allow Mic)');
        setMicHint('Browser address bar లో lock/mic icon క్లిక్ చేసి Microphone Allow చేయండి.');
        setShowKeyboard(true);
        return;
      }
      if (event.error === 'audio-capture') {
        setVisualMode('idle');
        setStatusLabel('మైక్రోఫోన్ కనెక్ట్ కాలేదు');
        setMicHint('Mic check చేయండి లేదా క్రింద Type చేసి మాట్లాడండి.');
        setShowKeyboard(true);
        return;
      }
      if (event.error === 'network') {
        setMicHint('Browser Speech service network error — మళ్లీ ప్రయత్నిస్తున్నాము లేదా క్రింద Type చేయండి.');
        setShowKeyboard(true);
      }
      consecutiveErrorsRef.current++;
    };

    rec.onend = () => {
      if (mySession !== recSessionIdRef.current) return;
      isListeningRef.current = false;
      setHearingVoice(false);
      if (silenceTimerRef.current) clearTimeout(silenceTimerRef.current);

      if (!callActiveRef.current || isMutedRef.current || isAiSpeakingRef.current || isProcessingRef.current) return;

      const spoken = capturedTranscriptRef.current.trim();
      capturedTranscriptRef.current = '';
      if (spoken.length >= 1) {
        handleCustomerSpeech(spoken, false);
        return;
      }

      // Seamlessly restart listening with brief backoff so Chrome keeps hearing continuously
      const delay = Math.min(1200, 180 + consecutiveErrorsRef.current * 220);
      if (restartTimerRef.current) clearTimeout(restartTimerRef.current);
      restartTimerRef.current = window.setTimeout(() => {
        if (mySession === recSessionIdRef.current && callActiveRef.current && !isMutedRef.current && !isAiSpeakingRef.current && !isProcessingRef.current) {
          startListeningSession();
        }
      }, delay);
    };

    try {
      rec.start();
    } catch {
      restartTimerRef.current = window.setTimeout(() => {
        if (callActiveRef.current && !isMutedRef.current && !isAiSpeakingRef.current && !isProcessingRef.current) {
          startListeningSession();
        }
      }, 350);
    }
  };

  const speakAlexVoice = async (text: string, autoListenAfter = true) => {
    stopListening();
    stopAudio();
    lastAiTextRef.current = text;
    setLiveAlexCaption(text);
    const seq = audioSeqRef.current;
    isAiSpeakingRef.current = true;
    setVisualMode('speaking');
    setStatusLabel(langRef.current === 'English' ? 'Alex is speaking...' : 'అలెక్స్ మాట్లాడుతున్నారు...');

    let playedBackendAudio = false;
    try {
      const res = await fetch(`/api/public/talk/${encodeURIComponent(token)}/tts`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text, language: langRef.current }),
      });
      if (res.ok) {
        const blob = await res.blob();
        if (seq !== audioSeqRef.current) return;
        const url = URL.createObjectURL(blob);
        if (!sharedAudioRef.current) {
          sharedAudioRef.current = new Audio();
          sharedAudioRef.current.setAttribute('playsinline', 'true');
        }
        const audio = sharedAudioRef.current;
        audio.src = url;
        currentUrlRef.current = url;
        playedBackendAudio = true;

        await new Promise<void>((resolve) => {
          audio.onended = () => resolve();
          audio.onerror = () => resolve();
          audio.onpause = () => resolve();
          audio.play().catch((playErr) => {
            // If browser blocked autoplay on auto-connect, prompt user for 1 tap to hear & speak
            if (playErr?.name === 'NotAllowedError') {
              setMicHint('వాయిస్ వినడానికి "మళ్లీ వినండి" లేదా అలెక్స్ ఫోటో మీద 1 సారి ట్యాప్ చేయండి.');
            }
            resolve();
          });
        });

        if (seq !== audioSeqRef.current) return;
        URL.revokeObjectURL(url);
        currentUrlRef.current = null;
      }
    } catch {
      // Fallback below
    }

    if (!playedBackendAudio && seq === audioSeqRef.current && 'speechSynthesis' in window) {
      await new Promise<void>((resolve) => {
        const utter = new SpeechSynthesisUtterance(text);
        utter.lang = langRef.current === 'English' ? 'en-IN' : 'te-IN';
        utter.rate = 0.98;
        utter.onend = () => resolve();
        utter.onerror = () => resolve();
        window.speechSynthesis.speak(utter);
      });
    }

    if (seq === audioSeqRef.current) {
      isAiSpeakingRef.current = false;
    }
    if (!callActiveRef.current) return;

    if (autoListenAfter && !isMutedRef.current) {
      idleNudgedRef.current = false;
      playSoftCue(660, 65);
      setVisualMode('listening');
      setStatusLabel(langRef.current === 'English' ? 'Listening... Speak now' : 'వింటున్నాను... మాట్లాడండి');
      // Start mic cleanly with zero hardware conflict
      window.setTimeout(() => startListeningSession(), 120);

      if (idleNudgeTimerRef.current) clearTimeout(idleNudgeTimerRef.current);
      idleNudgeTimerRef.current = window.setTimeout(() => {
        if (
          callActiveRef.current &&
          !isMutedRef.current &&
          !isAiSpeakingRef.current &&
          !isProcessingRef.current &&
          !capturedTranscriptRef.current &&
          !idleNudgedRef.current
        ) {
          idleNudgedRef.current = true;
          const nudge =
            langRef.current === 'English'
              ? 'Hello, are you able to hear me? Please go ahead whenever you are ready.'
              : 'హలో, మీరు నా మాట వింటున్నారా? దయచేసి మాట్లాడండి, నేను వింటున్నాను.';
          speakAlexVoice(nudge, true);
        }
      }, 22000);
    } else if (isMutedRef.current) {
      setVisualMode('idle');
      setStatusLabel('మైక్ మ్యూట్‌లో ఉంది');
    }
  };

  const handleCustomerSpeech = async (spokenText: string, interrupted = false) => {
    if (!callActiveRef.current || !callIdRef.current || isProcessingRef.current) return;
    isProcessingRef.current = true;
    stopListening();
    setLiveUserCaption(spokenText);
    setVisualMode('thinking');
    setStatusLabel(langRef.current === 'English' ? 'Alex is thinking...' : 'అలెక్స్ ఆలోచిస్తున్నారు...');

    try {
      const res = await fetch(`/api/public/talk/${encodeURIComponent(token)}/message`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ call_id: callIdRef.current, message: spokenText, interrupted }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'Error');

      isProcessingRef.current = false;
      if (data.detected_language === 'English' || data.detected_language === 'Telugu' || data.detected_language === 'Telugu-English') {
        setLanguage(data.detected_language);
        langRef.current = data.detected_language;
      }

      if (data.recorded_action) {
        const map: Record<string, string> = {
          book_consultation: '✅ ఉచిత కన్సల్టేషన్ బుక్ అయింది (Free Consultation Booked)',
          schedule_callback: '⏰ కాల్‌బ్యాక్ షెడ్యూల్ అయింది (Callback Scheduled)',
          send_brochure: '📩 బ్రోచర్ వివరాలు సేవ్ అయ్యాయి (Brochure Saved)',
        };
        const detail = data.recorded_action.scheduledTime || data.recorded_action.contact || '';
        setBookingBadge(`${map[data.recorded_action.type] || '✅ సేవ్ అయింది'}${detail ? ` — ${detail}` : ''}`);
      }

      if (data.should_end_call) {
        await speakAlexVoice(data.reply, false);
        finishCallUI('కాల్ పూర్తయింది — ధన్యవాదాలు!');
      } else {
        await speakAlexVoice(data.reply, true);
      }
    } catch {
      isProcessingRef.current = false;
      if (callActiveRef.current && !isMutedRef.current) {
        setVisualMode('listening');
        setStatusLabel('వింటున్నాను... మళ్లీ చెప్పండి');
        window.setTimeout(() => startListeningSession(), 300);
      }
    }
  };

  const finishCallUI = (msg: string) => {
    cleanupAll();
    setCallActive(false);
    setCallEnded(true);
    setTimerText('కాల్ ముగిసింది');
    setVisualMode('idle');
    setStatusLabel(msg);
  };

  const beginCall = async (isAutoConnect = false) => {
    if (callActiveRef.current) return;
    setCallEnded(false);
    setBookingBadge(null);
    setMicHint(null);
    setLiveUserCaption('');
    setVisualMode('thinking');
    setStatusLabel('కనెక్ట్ అవుతోంది...');

    // 1. Unlock playback element
    if (!sharedAudioRef.current) {
      sharedAudioRef.current = new Audio();
      sharedAudioRef.current.setAttribute('playsinline', 'true');
    }

    // 2. Request mic permission cleanly ONCE, then immediately release stream so SpeechRecognition gets 100% exclusive access!
    if (navigator.mediaDevices?.getUserMedia) {
      try {
        const permStream = await navigator.mediaDevices.getUserMedia({ audio: true });
        permStream.getTracks().forEach((t) => t.stop());
      } catch {
        if (!isAutoConnect) {
          setMicHint('Microphone permission denied — allow mic in browser or use Type below.');
          setShowKeyboard(true);
        }
      }
    }

    try {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      if ('wakeLock' in navigator) wakeLockRef.current = await (navigator as any).wakeLock.request('screen');
    } catch {}

    try {
      const res = await fetch(`/api/public/talk/${encodeURIComponent(token)}/start`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ language: langRef.current }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'Could not start call');

      callIdRef.current = data.call_id;
      callActiveRef.current = true;
      isMutedRef.current = false;
      setCallActive(true);
      setIsMuted(false);

      startMsRef.current = Date.now();
      timerIntervalRef.current = window.setInterval(() => {
        const s = Math.floor((Date.now() - startMsRef.current) / 1000);
        setTimerText(`${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`);
      }, 1000);
      setTimerText('00:00');

      await speakAlexVoice(data.opening.reply, true);
    } catch {
      setVisualMode('ringing');
      setStatusLabel('కనెక్ట్ కాలేదు — మళ్లీ ప్రయత్నించండి');
    }
  };

  const handleHangup = () => {
    const activeId = callIdRef.current;
    const duration = startMsRef.current ? Math.floor((Date.now() - startMsRef.current) / 1000) : 0;
    finishCallUI('కాల్ ముగిసింది — ధన్యవాదాలు!');
    if (activeId) {
      fetch(`/api/public/talk/${encodeURIComponent(token)}/end`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ call_id: activeId, duration_seconds: duration }),
      }).catch(() => {});
    }
  };

  const toggleMute = () => {
    if (!callActiveRef.current) return;
    const next = !isMutedRef.current;
    isMutedRef.current = next;
    setIsMuted(next);
    if (next) {
      stopListening();
      if (!isAiSpeakingRef.current) {
        setVisualMode('idle');
        setStatusLabel('మైక్ మ్యూట్‌లో ఉంది');
      }
    } else if (!isAiSpeakingRef.current && !isProcessingRef.current) {
      startListeningSession();
    }
  };

  const handleTypedSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!typedText.trim()) return;
    const msg = typedText.trim();
    setTypedText('');
    stopAudio();
    handleCustomerSpeech(msg, isAiSpeakingRef.current);
  };

  return (
    <div
      className="min-h-screen w-full flex items-center justify-center text-slate-50 select-none overflow-hidden"
      style={{ background: 'radial-gradient(circle at 50% 24%, #0f1f42 0%, #081022 52%, #040812 100%)' }}
    >
      <main className="w-full max-w-[460px] h-[100dvh] flex flex-col items-center justify-between px-5 py-6 text-center relative">
        {/* Top Header */}
        <header className="flex flex-col items-center gap-1.5">
          <div className="text-[11px] font-bold tracking-wider uppercase text-teal-300 bg-teal-500/15 border border-teal-400/35 px-3.5 py-1 rounded-full">
            AIM COMPUTERS • LIVE AI VOICE CALL
          </div>
          <h1 className="text-2xl font-bold mt-0.5">అలెక్స్ (Alex)</h1>
          <div className="text-sm font-semibold text-slate-400 tabular-nums min-h-[20px]">{timerText}</div>

          {!loadError && (
            <div className="flex items-center gap-1.5 mt-1">
              {(['Telugu', 'Telugu-English', 'English'] as const).map((l) => (
                <button
                  key={l}
                  onClick={() => setLanguage(l)}
                  className={`text-[11px] px-2.5 py-0.5 rounded-full border transition-colors ${
                    language === l
                      ? 'bg-teal-500/25 border-teal-400 text-teal-200 font-semibold'
                      : 'bg-slate-900/50 border-slate-700 text-slate-400 hover:text-slate-200'
                  }`}
                >
                  {l === 'Telugu' ? 'తెలుగు (te-IN)' : l === 'Telugu-English' ? 'Telugu-English' : 'English (en-IN)'}
                </button>
              ))}
            </div>
          )}
        </header>

        {/* Center Alex Portrait with Glowing Dynamic Voice Aura */}
        <section
          onClick={interruptAndListenNow}
          className="relative w-52 h-52 grid place-items-center my-2 cursor-pointer"
          title="Tap to interrupt Alex or wake mic immediately"
        >
          <div
            className={`absolute inset-0 rounded-full border-2 transition-all duration-300 ${
              visualMode === 'ringing'
                ? 'border-emerald-400/40 animate-ping'
                : visualMode === 'speaking'
                ? 'border-teal-400/55 animate-pulse scale-105'
                : visualMode === 'listening'
                ? 'border-emerald-400/55 animate-ping'
                : 'border-transparent'
            }`}
          />
          <div
            className={`absolute inset-3 rounded-full border-2 transition-all duration-300 ${
              visualMode === 'speaking'
                ? 'border-blue-400/80 shadow-[0_0_38px_rgba(59,130,246,0.45)] animate-pulse'
                : visualMode === 'listening'
                ? 'border-emerald-400/85 shadow-[0_0_38px_rgba(16,185,129,0.45)]'
                : visualMode === 'thinking'
                ? 'border-slate-600/30 border-t-sky-400 animate-spin'
                : visualMode === 'ringing'
                ? 'border-emerald-400/60'
                : 'border-slate-700/40'
            }`}
          />
          <div
            className={`w-40 h-40 rounded-full overflow-hidden border-[3px] shadow-2xl bg-slate-900 relative z-10 transition-transform duration-200 ${
              hearingVoice ? 'scale-105 border-emerald-400 shadow-[0_0_36px_rgba(16,185,129,0.6)]' : 'border-white/25'
            }`}
          >
            <img src="/alex-avatar.jpg" alt="Alex — AIM Computers AI Assistant" className="w-full h-full object-cover" />
          </div>
        </section>

        {/* Live Status, Instant Speak/Interrupt Action, & Real-Time Captions */}
        <section className="flex flex-col items-center gap-2 w-full">
          <div className="flex items-center gap-2 flex-wrap justify-center">
            <div
              className={`text-xs font-semibold px-3.5 py-1.5 rounded-full border ${
                visualMode === 'listening'
                  ? 'text-emerald-300 border-emerald-400/50 bg-emerald-500/15'
                  : visualMode === 'speaking'
                  ? 'text-blue-200 border-blue-400/50 bg-blue-500/15'
                  : 'text-slate-200 border-slate-700 bg-slate-900/70'
              }`}
            >
              {statusLabel}
            </div>

            {callActive && visualMode === 'speaking' && (
              <button
                onClick={interruptAndListenNow}
                className="inline-flex items-center gap-1.5 text-xs font-semibold px-3 py-1.5 rounded-full bg-amber-500/20 border border-amber-400/50 text-amber-200 hover:bg-amber-500/30"
              >
                <Hand className="w-3.5 h-3.5" /> Speak Now
              </button>
            )}

            {callActive && visualMode === 'listening' && liveUserCaption && (
              <button
                onClick={commitCapturedSpeech}
                className="inline-flex items-center gap-1 text-xs font-semibold px-3 py-1.5 rounded-full bg-emerald-600 hover:bg-emerald-500 text-white"
              >
                <Send className="w-3 h-3" /> Send Now
              </button>
            )}
          </div>

          {/* Real-Time Captions Box (so user ALWAYS sees what Alex says & what Mic hears!) */}
          {(liveAlexCaption || liveUserCaption) && (
            <div className="w-full rounded-2xl bg-slate-900/70 border border-slate-700/60 px-4 py-2.5 text-left space-y-1.5 max-h-28 overflow-y-auto">
              {liveAlexCaption && (
                <p className="text-xs text-slate-200 leading-relaxed">
                  <span className="font-bold text-teal-300">Alex: </span>
                  {liveAlexCaption}
                </p>
              )}
              {liveUserCaption && (
                <p className="text-xs text-emerald-300 leading-relaxed">
                  <span className="font-bold">🎙️ You: </span>
                  {liveUserCaption}
                </p>
              )}
            </div>
          )}

          {micHint && (
            <p className="text-[11px] text-amber-300 bg-amber-950/50 border border-amber-500/40 rounded-lg px-3 py-1.5 max-w-sm">
              {micHint}
            </p>
          )}

          {bookingBadge && (
            <div className="text-xs font-semibold text-emerald-200 bg-emerald-500/20 border border-emerald-400/50 px-3.5 py-1.5 rounded-xl max-w-xs">
              {bookingBadge}
            </div>
          )}

          {loadError && (
            <a href="/" className="text-xs font-semibold text-teal-300 underline mt-1">
              Open AIM Computers Admin Dashboard
            </a>
          )}

          {showKeyboard && callActive && (
            <form onSubmit={handleTypedSubmit} className="w-full flex items-center gap-2 mt-0.5">
              <input
                className="flex-1 rounded-full bg-slate-900/90 border border-slate-700 px-3.5 py-2 text-xs text-white placeholder:text-slate-400 focus:outline-none focus:border-teal-400"
                placeholder="Type your response here (Telugu / English)..."
                value={typedText}
                onChange={(e) => setTypedText(e.target.value)}
              />
              <button type="submit" className="p-2 rounded-full bg-teal-600 hover:bg-teal-500 text-white">
                <Send className="w-4 h-4" />
              </button>
            </form>
          )}
        </section>

        {/* Bottom Phone Call Controls */}
        <footer className="w-full flex items-center justify-center gap-5 min-h-[82px]">
          {!callActive && !callEnded && (
            <button
              onClick={() => beginCall(false)}
              disabled={!customer || !!loadError}
              className="inline-flex items-center gap-2.5 px-9 py-4 rounded-full text-base font-bold text-white shadow-[0_14px_34px_rgba(16,185,129,0.45)] bg-gradient-to-br from-emerald-500 to-emerald-600 hover:from-emerald-400 hover:to-emerald-600 disabled:opacity-50 transition-transform active:scale-95"
            >
              <Phone className="w-5 h-5" /> కాల్ ఎత్తండి (Answer Call)
            </button>
          )}

          {callActive && (
            <div className="flex items-center justify-center gap-4">
              <div className="flex flex-col items-center gap-1">
                <button
                  onClick={toggleMute}
                  className={`w-13 h-13 p-3.5 rounded-full border grid place-items-center transition-all ${
                    isMuted
                      ? 'bg-amber-500/25 border-amber-400 text-amber-300'
                      : 'bg-slate-800/85 border-slate-600/50 text-white hover:bg-slate-700'
                  }`}
                >
                  {isMuted ? <MicOff className="w-5 h-5" /> : <Mic className="w-5 h-5" />}
                </button>
                <span className="text-[11px] text-slate-400 font-medium">{isMuted ? 'మ్యూట్' : 'మైక్ ఆన్'}</span>
              </div>

              <div className="flex flex-col items-center gap-1">
                <button
                  onClick={handleHangup}
                  className="w-16 h-16 rounded-full bg-gradient-to-br from-rose-500 to-red-600 text-white grid place-items-center shadow-[0_12px_28px_rgba(239,68,68,0.45)] hover:from-rose-400 transition-transform active:scale-95"
                >
                  <PhoneOff className="w-6 h-6" />
                </button>
                <span className="text-[11px] text-slate-400 font-medium">ముగించండి</span>
              </div>

              <div className="flex flex-col items-center gap-1">
                <button
                  onClick={() => lastAiTextRef.current && !isProcessingRef.current && speakAlexVoice(lastAiTextRef.current, !isMutedRef.current)}
                  className="w-13 h-13 p-3.5 rounded-full bg-slate-800/85 border border-slate-600/50 text-white grid place-items-center hover:bg-slate-700"
                >
                  <Volume2 className="w-5 h-5" />
                </button>
                <span className="text-[11px] text-slate-400 font-medium">మళ్లీ వినండి</span>
              </div>

              <div className="flex flex-col items-center gap-1">
                <button
                  onClick={() => setShowKeyboard((k) => !k)}
                  className={`w-12 h-12 rounded-full border grid place-items-center ${
                    showKeyboard ? 'bg-teal-600/30 border-teal-400 text-teal-200' : 'bg-slate-800/75 border-slate-700 text-slate-300'
                  }`}
                  title="Type reply (optional)"
                >
                  <Keyboard className="w-4 h-4" />
                </button>
                <span className="text-[11px] text-slate-400 font-medium">Type</span>
              </div>
            </div>
          )}

          {callEnded && (
            <button
              onClick={() => beginCall(false)}
              className="inline-flex items-center gap-2.5 px-8 py-4 rounded-full text-base font-bold text-white shadow-[0_14px_34px_rgba(16,185,129,0.45)] bg-gradient-to-br from-emerald-500 to-emerald-600"
            >
              <Phone className="w-5 h-5" /> మళ్లీ కాల్ చేయండి (Call Again)
            </button>
          )}
        </footer>
      </main>
    </div>
  );
}
