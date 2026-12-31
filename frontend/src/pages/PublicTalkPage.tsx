import React, { useEffect, useRef, useState } from 'react';
import { Keyboard, Mic, MicOff, Phone, PhoneOff, Send, Volume2 } from 'lucide-react';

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
  const [timerText, setTimerText] = useState('ఇన్‌కమింగ్ కాల్...');
  const [bookingBadge, setBookingBadge] = useState<string | null>(null);
  const [showKeyboard, setShowKeyboard] = useState(false);
  const [typedText, setTypedText] = useState('');

  // Mutable refs for real-time audio / mic / barge-in state
  const callIdRef = useRef<number | null>(null);
  const callActiveRef = useRef(false);
  const isMutedRef = useRef(false);
  const isAiSpeakingRef = useRef(false);
  const isProcessingRef = useRef(false);
  const isListeningRef = useRef(false);
  const lastAiTextRef = useRef('');
  const langRef = useRef<'Telugu' | 'Telugu-English' | 'English'>('Telugu');
  const audioSeqRef = useRef(0);
  const sharedAudioRef = useRef<HTMLAudioElement | null>(null);
  const currentUrlRef = useRef<string | null>(null);
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const recognitionRef = useRef<any>(null);
  const restartTimerRef = useRef<number | null>(null);
  const silenceTimerRef = useRef<number | null>(null);
  const idleNudgeTimerRef = useRef<number | null>(null);
  const idleNudgedRef = useRef(false);
  const timerIntervalRef = useRef<number | null>(null);
  const startMsRef = useRef(0);
  const consecutiveErrorsRef = useRef(0);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const bargeStreamRef = useRef<MediaStream | null>(null);
  const bargeAnalyserRef = useRef<AnalyserNode | null>(null);
  const bargeIntervalRef = useRef<number | null>(null);
  const aiSpeakStartedAtRef = useRef(0);
  const loudFramesRef = useRef(0);
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const wakeLockRef = useRef<any>(null);

  useEffect(() => {
    langRef.current = language;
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
        setStatusLabel(`నమస్తే ${data.customer.name} గారు — కాల్ ఎత్తండి`);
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

  const playSoftCue = (freq = 660, durationMs = 70) => {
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
      gain.gain.exponentialRampToValueAtTime(0.045, ctx.currentTime + 0.015);
      gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + durationMs / 1000);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start();
      osc.stop(ctx.currentTime + durationMs / 1000 + 0.02);
    } catch {
      // ignore audio cue failure
    }
  };

  const stopAudio = () => {
    audioSeqRef.current++;
    isAiSpeakingRef.current = false;
    if (idleNudgeTimerRef.current) clearTimeout(idleNudgeTimerRef.current);
    if (sharedAudioRef.current) {
      try { sharedAudioRef.current.pause(); } catch {}
    }
    if (currentUrlRef.current) {
      URL.revokeObjectURL(currentUrlRef.current);
      currentUrlRef.current = null;
    }
    if ('speechSynthesis' in window) {
      window.speechSynthesis.cancel();
    }
  };

  const teardownBargeIn = () => {
    if (bargeIntervalRef.current) {
      clearInterval(bargeIntervalRef.current);
      bargeIntervalRef.current = null;
    }
    bargeAnalyserRef.current = null;
    loudFramesRef.current = 0;
    if (bargeStreamRef.current) {
      bargeStreamRef.current.getTracks().forEach((t) => t.stop());
      bargeStreamRef.current = null;
    }
  };

  const stopListening = () => {
    if (restartTimerRef.current) clearTimeout(restartTimerRef.current);
    if (silenceTimerRef.current) clearTimeout(silenceTimerRef.current);
    if (idleNudgeTimerRef.current) clearTimeout(idleNudgeTimerRef.current);
    setHearingVoice(false);
    if (recognitionRef.current && isListeningRef.current) {
      try { recognitionRef.current.abort(); } catch {}
    }
    isListeningRef.current = false;
  };

  const cleanupAll = () => {
    callActiveRef.current = false;
    stopListening();
    stopAudio();
    teardownBargeIn();
    if (timerIntervalRef.current) clearInterval(timerIntervalRef.current);
    if (wakeLockRef.current) {
      try { wakeLockRef.current.release(); } catch {}
      wakeLockRef.current = null;
    }
  };

  const triggerBargeIn = () => {
    if (!callActiveRef.current || !isAiSpeakingRef.current || isMutedRef.current || isProcessingRef.current) return;
    teardownBargeIn();
    stopAudio();
    playSoftCue(740, 55);
    setVisualMode('listening');
    setStatusLabel('వింటున్నాను... మాట్లాడండి');
    window.setTimeout(() => startAutoListening(), 120);
  };

  const setupVoiceBargeIn = async () => {
    if (bargeAnalyserRef.current || !navigator.mediaDevices?.getUserMedia) return;
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true },
      });
      bargeStreamRef.current = stream;
      const AC = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
      if (!AC) return;
      if (!audioCtxRef.current) audioCtxRef.current = new AC();
      if (audioCtxRef.current.state === 'suspended') await audioCtxRef.current.resume();
      const source = audioCtxRef.current.createMediaStreamSource(stream);
      const analyser = audioCtxRef.current.createAnalyser();
      analyser.fftSize = 512;
      source.connect(analyser);
      bargeAnalyserRef.current = analyser;

      const dataArr = new Uint8Array(analyser.fftSize);
      bargeIntervalRef.current = window.setInterval(() => {
        if (!callActiveRef.current || !isAiSpeakingRef.current || isMutedRef.current || isProcessingRef.current) {
          loudFramesRef.current = 0;
          return;
        }
        if (Date.now() - aiSpeakStartedAtRef.current < 500) {
          loudFramesRef.current = 0;
          return;
        }
        analyser.getByteTimeDomainData(dataArr);
        let sumSq = 0;
        for (let i = 0; i < dataArr.length; i++) {
          const norm = (dataArr[i] - 128) / 128;
          sumSq += norm * norm;
        }
        const rms = Math.sqrt(sumSq / dataArr.length);
        if (rms > 0.085) {
          loudFramesRef.current++;
          if (loudFramesRef.current >= 4) {
            loudFramesRef.current = 0;
            triggerBargeIn();
          }
        } else {
          loudFramesRef.current = Math.max(0, loudFramesRef.current - 1);
        }
      }, 60);
    } catch {
      // Tap-avatar interrupt still works if mic stream unavailable
    }
  };

  const initRecognition = () => {
    const SR = (window as unknown as { SpeechRecognition?: unknown; webkitSpeechRecognition?: unknown }).SpeechRecognition
      || (window as unknown as { webkitSpeechRecognition?: unknown }).webkitSpeechRecognition;
    if (!SR) return null;
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const rec = new (SR as any)();
    rec.lang = langRef.current === 'English' ? 'en-IN' : 'te-IN';
    rec.continuous = false;
    rec.interimResults = true;
    rec.maxAlternatives = 1;

    let capturedFinal = '';
    let capturedInterim = '';

    rec.onstart = () => {
      isListeningRef.current = true;
      capturedFinal = '';
      capturedInterim = '';
      consecutiveErrorsRef.current = 0;
      if (callActiveRef.current && !isAiSpeakingRef.current && !isProcessingRef.current && !isMutedRef.current) {
        setVisualMode('listening');
        setStatusLabel(langRef.current === 'English' ? 'Listening... Speak now' : 'వింటున్నాను... మాట్లాడండి');
      }
    };

    rec.onresult = (event: { resultIndex: number; results: ArrayLike<{ isFinal: boolean; 0: { transcript: string } }> }) => {
      let fStr = '';
      let iStr = '';
      for (let i = event.resultIndex; i < event.results.length; i++) {
        const piece = event.results[i][0].transcript;
        if (event.results[i].isFinal) fStr += piece;
        else iStr += piece;
      }
      if (fStr.trim()) capturedFinal = (capturedFinal + ' ' + fStr).trim();
      if (iStr.trim()) capturedInterim = iStr.trim();

      if (capturedFinal || capturedInterim) {
        setHearingVoice(true);
        if (silenceTimerRef.current) clearTimeout(silenceTimerRef.current);
        silenceTimerRef.current = window.setTimeout(() => {
          if (isListeningRef.current && (capturedFinal || capturedInterim)) {
            try { rec.stop(); } catch {}
          }
        }, 1300);
      }
    };

    rec.onerror = (event: { error: string }) => {
      isListeningRef.current = false;
      if (silenceTimerRef.current) clearTimeout(silenceTimerRef.current);
      setHearingVoice(false);
      if (event.error === 'not-allowed' || event.error === 'service-not-allowed') {
        setVisualMode('idle');
        setStatusLabel('మైక్రోఫోన్ అనుమతి ఇవ్వండి (Allow Mic)');
        return;
      }
      consecutiveErrorsRef.current++;
    };

    rec.onend = () => {
      isListeningRef.current = false;
      if (silenceTimerRef.current) clearTimeout(silenceTimerRef.current);
      setHearingVoice(false);
      if (!callActiveRef.current || isMutedRef.current || isAiSpeakingRef.current || isProcessingRef.current) return;

      const spoken = (capturedFinal || capturedInterim).trim();
      capturedFinal = '';
      capturedInterim = '';

      if (spoken.length >= 2) {
        handleCustomerSpeech(spoken, false);
      } else {
        const delay = Math.min(1800, 300 + consecutiveErrorsRef.current * 280);
        if (restartTimerRef.current) clearTimeout(restartTimerRef.current);
        restartTimerRef.current = window.setTimeout(() => startAutoListening(), delay);
      }
    };

    return rec;
  };

  const startAutoListening = () => {
    if (!callActiveRef.current || isMutedRef.current || isAiSpeakingRef.current || isProcessingRef.current) return;
    teardownBargeIn();
    if (!recognitionRef.current) {
      recognitionRef.current = initRecognition();
    }
    if (!recognitionRef.current) {
      setVisualMode('idle');
      setStatusLabel('Use Chrome for mic, or tap Keyboard icon below');
      setShowKeyboard(true);
      return;
    }
    recognitionRef.current.lang = langRef.current === 'English' ? 'en-IN' : 'te-IN';
    if (isListeningRef.current) return;
    try {
      recognitionRef.current.start();
    } catch {
      restartTimerRef.current = window.setTimeout(() => {
        if (callActiveRef.current && !isMutedRef.current && !isAiSpeakingRef.current && !isProcessingRef.current && !isListeningRef.current) {
          try { recognitionRef.current?.start(); } catch {}
        }
      }, 500);
    }
  };

  const speakAlexVoice = async (text: string, autoListenAfter = true) => {
    stopListening();
    stopAudio();
    lastAiTextRef.current = text;
    const seq = audioSeqRef.current;
    isAiSpeakingRef.current = true;
    aiSpeakStartedAtRef.current = Date.now();
    loudFramesRef.current = 0;
    setVisualMode('speaking');
    setStatusLabel(langRef.current === 'English' ? 'Alex is speaking...' : 'అలెక్స్ మాట్లాడుతున్నారు...');

    if (!isMutedRef.current) setupVoiceBargeIn();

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
          audio.play().catch(() => resolve());
        });

        if (seq !== audioSeqRef.current) return;
        URL.revokeObjectURL(url);
        currentUrlRef.current = null;
      }
    } catch {
      // Fallback below
    }

    // Browser SpeechSynthesis fallback if backend TTS unavailable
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
      playSoftCue(660, 75);
      setVisualMode('listening');
      setStatusLabel(langRef.current === 'English' ? 'Listening... Speak now' : 'వింటున్నాను... మాట్లాడండి');
      window.setTimeout(() => startAutoListening(), 180);

      if (idleNudgeTimerRef.current) clearTimeout(idleNudgeTimerRef.current);
      idleNudgeTimerRef.current = window.setTimeout(() => {
        if (callActiveRef.current && !isMutedRef.current && !isAiSpeakingRef.current && !isProcessingRef.current && !idleNudgedRef.current) {
          idleNudgedRef.current = true;
          const nudge =
            langRef.current === 'English'
              ? 'Hello, are you still there? Feel free to ask if you have any questions.'
              : 'హలో, మీరు నా మాట వింటున్నారా? మీకు ఏదైనా సందేహం ఉంటే అడగండి.';
          speakAlexVoice(nudge, true);
        }
      }, 20000);
    } else if (isMutedRef.current) {
      setVisualMode('idle');
      setStatusLabel('మైక్ మ్యూట్‌లో ఉంది');
    }
  };

  const handleCustomerSpeech = async (spokenText: string, interrupted = false) => {
    if (!callActiveRef.current || !callIdRef.current || isProcessingRef.current) return;
    isProcessingRef.current = true;
    stopListening();
    setVisualMode('thinking');
    setStatusLabel(langRef.current === 'English' ? 'Just a moment...' : 'దయచేసి వేచి ఉండండి...');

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
          send_brochure: '📩 బ్రోచర్ వివరాలు సేవ్ అయ్యాయి (Brochure Details Saved)',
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
        window.setTimeout(() => startAutoListening(), 400);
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

  const beginCall = async () => {
    setCallEnded(false);
    setBookingBadge(null);
    setVisualMode('thinking');
    setStatusLabel('కనెక్ట్ అవుతోంది...');

    if (!sharedAudioRef.current) {
      sharedAudioRef.current = new Audio();
      sharedAudioRef.current.setAttribute('playsinline', 'true');
    }
    try {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      if ('wakeLock' in navigator) wakeLockRef.current = await (navigator as any).wakeLock.request('screen');
    } catch {}

    await setupVoiceBargeIn();
    if (!recognitionRef.current) recognitionRef.current = initRecognition();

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
      startAutoListening();
    }
  };

  const handleTypedSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!typedText.trim()) return;
    const msg = typedText.trim();
    setTypedText('');
    handleCustomerSpeech(msg, isAiSpeakingRef.current);
  };

  return (
    <div
      className="min-h-screen w-full flex items-center justify-center text-slate-50 select-none overflow-hidden"
      style={{ background: 'radial-gradient(circle at 50% 28%, #0f1f42 0%, #081022 52%, #040812 100%)' }}
    >
      <main className="w-full max-w-[440px] h-[100dvh] flex flex-col items-center justify-between px-6 py-7 text-center relative">
        {/* Top Header */}
        <header className="flex flex-col items-center gap-1.5">
          <div className="text-[11px] font-bold tracking-wider uppercase text-teal-300 bg-teal-500/15 border border-teal-400/35 px-3.5 py-1 rounded-full">
            AIM COMPUTERS • LIVE AI VOICE CALL
          </div>
          <h1 className="text-2xl font-bold mt-1">అలెక్స్ (Alex)</h1>
          <div className="text-sm font-semibold text-slate-400 tabular-nums min-h-[20px]">{timerText}</div>

          {/* Language Selector before or during call */}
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
                  {l}
                </button>
              ))}
            </div>
          )}
        </header>

        {/* Center Alex Portrait with Glowing Dynamic Voice Aura */}
        <section
          onClick={() => { if (callActiveRef.current && isAiSpeakingRef.current) triggerBargeIn(); }}
          className="relative w-60 h-60 grid place-items-center my-auto cursor-pointer"
          title="Tap while Alex speaks to interrupt"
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
            className={`absolute inset-3.5 rounded-full border-2 transition-all duration-300 ${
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
            className={`w-44 h-44 rounded-full overflow-hidden border-[3px] shadow-2xl bg-slate-900 relative z-10 transition-transform duration-200 ${
              hearingVoice ? 'scale-105 border-emerald-400 shadow-[0_0_36px_rgba(16,185,129,0.55)]' : 'border-white/25'
            }`}
          >
            <img src="/alex-avatar.jpg" alt="Alex — AIM Computers AI Assistant" className="w-full h-full object-cover" />
          </div>
        </section>

        {/* Live Status Pill & Booking Confirmation Badge */}
        <section className="flex flex-col items-center gap-2.5 min-h-[76px] w-full">
          <div
            className={`text-sm font-semibold px-4 py-1.5 rounded-full border ${
              visualMode === 'listening'
                ? 'text-emerald-300 border-emerald-400/45 bg-emerald-500/15'
                : visualMode === 'speaking'
                ? 'text-blue-200 border-blue-400/45 bg-blue-500/15'
                : 'text-slate-200 border-slate-700 bg-slate-900/70'
            }`}
          >
            {statusLabel}
          </div>

          {bookingBadge && (
            <div className="text-xs font-semibold text-emerald-200 bg-emerald-500/20 border border-emerald-400/50 px-3.5 py-1.5 rounded-xl max-w-xs">
              {bookingBadge}
            </div>
          )}

          {showKeyboard && callActive && (
            <form onSubmit={handleTypedSubmit} className="w-full flex items-center gap-2 mt-1">
              <input
                className="flex-1 rounded-full bg-slate-900/90 border border-slate-700 px-3.5 py-2 text-xs text-white placeholder:text-slate-400 focus:outline-none focus:border-teal-400"
                placeholder="Type your response here..."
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
        <footer className="w-full flex items-center justify-center gap-6 min-h-[86px]">
          {!callActive && !callEnded && (
            <button
              onClick={beginCall}
              disabled={!customer || !!loadError}
              className="inline-flex items-center gap-2.5 px-9 py-4 rounded-full text-base font-bold text-white shadow-[0_14px_34px_rgba(16,185,129,0.45)] bg-gradient-to-br from-emerald-500 to-emerald-600 hover:from-emerald-400 hover:to-emerald-600 disabled:opacity-50 transition-transform active:scale-95"
            >
              <Phone className="w-5 h-5" /> కాల్ ఎత్తండి (Answer Call)
            </button>
          )}

          {callActive && (
            <div className="flex items-center justify-center gap-5">
              <div className="flex flex-col items-center gap-1.5">
                <button
                  onClick={toggleMute}
                  className={`w-14 h-14 rounded-full border grid place-items-center transition-all ${
                    isMuted
                      ? 'bg-amber-500/25 border-amber-400 text-amber-300'
                      : 'bg-slate-800/85 border-slate-600/50 text-white hover:bg-slate-700'
                  }`}
                >
                  {isMuted ? <MicOff className="w-5 h-5" /> : <Mic className="w-5 h-5" />}
                </button>
                <span className="text-[11px] text-slate-400 font-medium">{isMuted ? 'మ్యూట్' : 'మైక్ ఆన్'}</span>
              </div>

              <div className="flex flex-col items-center gap-1.5">
                <button
                  onClick={handleHangup}
                  className="w-16 h-16 rounded-full bg-gradient-to-br from-rose-500 to-red-600 text-white grid place-items-center shadow-[0_12px_28px_rgba(239,68,68,0.45)] hover:from-rose-400 transition-transform active:scale-95"
                >
                  <PhoneOff className="w-6 h-6" />
                </button>
                <span className="text-[11px] text-slate-400 font-medium">ముగించండి</span>
              </div>

              <div className="flex flex-col items-center gap-1.5">
                <button
                  onClick={() => lastAiTextRef.current && !isProcessingRef.current && speakAlexVoice(lastAiTextRef.current, !isMutedRef.current)}
                  className="w-14 h-14 rounded-full bg-slate-800/85 border border-slate-600/50 text-white grid place-items-center hover:bg-slate-700"
                >
                  <Volume2 className="w-5 h-5" />
                </button>
                <span className="text-[11px] text-slate-400 font-medium">మళ్లీ వినండి</span>
              </div>

              <div className="flex flex-col items-center gap-1.5">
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
              onClick={beginCall}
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
