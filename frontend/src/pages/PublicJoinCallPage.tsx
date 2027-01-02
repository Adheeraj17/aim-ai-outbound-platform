import React, { useState } from 'react';
import { PhoneCall } from 'lucide-react';

export function PublicJoinCallPage() {
  const [fullName, setFullName] = useState('');
  const [phoneNumber, setPhoneNumber] = useState('');
  const [customerType, setCustomerType] = useState<'Education Lead' | 'Software Solutions Lead'>('Education Lead');
  const [language, setLanguage] = useState<'Telugu' | 'Telugu-English' | 'English'>('Telugu');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleJoin = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    if (!fullName.trim() || !phoneNumber.trim()) {
      setError('దయచేసి మీ పేరు మరియు ఫోన్ నంబర్ ఇవ్వండి (Please enter your name and phone number).');
      return;
    }
    setLoading(true);
    try {
      const res = await fetch('/api/public/talk/join', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          full_name: fullName.trim(),
          phone_number: phoneNumber.trim(),
          customer_type: customerType,
          preferred_language: language,
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'Could not start call.');
      // Navigate straight into the live hands-free Alex Voice Call screen!
      window.location.href = data.talk_path;
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to connect right now.');
      setLoading(false);
    }
  };

  return (
    <div
      className="min-h-screen w-full flex items-center justify-center p-4 text-slate-50"
      style={{ background: 'radial-gradient(circle at 50% 20%, #0f1f42 0%, #081022 55%, #040812 100%)' }}
    >
      <div className="w-full max-w-md rounded-3xl bg-slate-900/75 border border-slate-700/60 backdrop-blur-md shadow-2xl p-6 sm:p-7 space-y-5">
        {/* Header & Alex Avatar */}
        <div className="flex flex-col items-center text-center">
          <div className="text-[11px] font-bold tracking-wider uppercase text-teal-300 bg-teal-500/15 border border-teal-400/35 px-3.5 py-1 rounded-full mb-3">
            AIM COMPUTERS • LIVE AI VOICE CALL
          </div>
          <div className="w-24 h-24 rounded-full overflow-hidden border-[3px] border-teal-400/70 shadow-[0_0_28px_rgba(20,184,166,0.35)] mb-3">
            <img src="/alex-avatar.jpg" alt="Alex — AIM Computers AI Assistant" className="w-full h-full object-cover" />
          </div>
          <h1 className="text-xl font-bold text-white">అలెక్స్ (Alex) తో లైవ్ కాల్</h1>
          <p className="text-xs text-slate-300 mt-1">
            Computer Courses &amp; Software Solutions గురించి తెలుసుకోవడానికి మీ వివరాలు ఇవ్వండి — వెంటనే లైవ్ వాయిస్ కాల్ కనెక్ట్ అవుతుంది!
          </p>
        </div>

        {error && (
          <div className="rounded-xl bg-rose-950/60 border border-rose-500/50 px-3.5 py-2.5 text-xs text-rose-200">
            {error}
          </div>
        )}

        <form onSubmit={handleJoin} className="space-y-3.5">
          <div>
            <label className="block text-xs font-semibold text-slate-300 mb-1">మీ పేరు (Your Name) *</label>
            <input
              className="w-full rounded-xl bg-slate-950/80 border border-slate-700 px-3.5 py-2.5 text-sm text-white placeholder:text-slate-500 focus:outline-none focus:border-teal-400"
              placeholder="e.g., Dheeraj / Ravi"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              required
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-300 mb-1">ఫోన్ నంబర్ (Mobile Number) *</label>
            <input
              type="tel"
              className="w-full rounded-xl bg-slate-950/80 border border-slate-700 px-3.5 py-2.5 text-sm text-white placeholder:text-slate-500 focus:outline-none focus:border-teal-400"
              placeholder="10-digit mobile number"
              value={phoneNumber}
              onChange={(e) => setPhoneNumber(e.target.value)}
              required
            />
          </div>

          <div className="grid grid-cols-2 gap-2.5">
            <div>
              <label className="block text-xs font-semibold text-slate-300 mb-1">ఆసక్తి (Topic)</label>
              <select
                className="w-full rounded-xl bg-slate-950/80 border border-slate-700 px-3 py-2.5 text-xs text-white focus:outline-none focus:border-teal-400"
                value={customerType}
                onChange={(e) => setCustomerType(e.target.value as 'Education Lead' | 'Software Solutions Lead')}
              >
                <option value="Education Lead">Computer Courses</option>
                <option value="Software Solutions Lead">Business Software</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-300 mb-1">భాష (Language)</label>
              <select
                className="w-full rounded-xl bg-slate-950/80 border border-slate-700 px-3 py-2.5 text-xs text-white focus:outline-none focus:border-teal-400"
                value={language}
                onChange={(e) => setLanguage(e.target.value as 'Telugu' | 'Telugu-English' | 'English')}
              >
                <option value="Telugu">తెలుగు (Telugu)</option>
                <option value="Telugu-English">Telugu-English</option>
                <option value="English">English</option>
              </select>
            </div>
          </div>

          <button
            type="submit"
            disabled={loading}
            className="w-full mt-2 inline-flex items-center justify-center gap-2.5 px-6 py-3.5 rounded-full text-sm font-bold text-white shadow-[0_14px_30px_rgba(16,185,129,0.45)] bg-gradient-to-r from-emerald-500 to-teal-500 hover:from-emerald-400 hover:to-teal-400 disabled:opacity-50 transition-transform active:scale-95"
          >
            <PhoneCall className="w-5 h-5" />
            {loading ? 'కనెక్ట్ అవుతోంది...' : 'అలెక్స్ తో లైవ్ కాల్ స్టార్ట్ చేయండి'}
          </button>
        </form>

        <p className="text-[11px] text-center text-slate-400">
          AIM Computers — Computer Education &amp; Software Solutions
        </p>
      </div>
    </div>
  );
}
