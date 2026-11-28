import React, { useState } from 'react';
import { ArrowRight, CheckCircle2, Lock, Sparkles, ShieldCheck } from 'lucide-react';
import { api, ApiError, saveTokens } from '../api/client';
import type { User } from '../types/api';

interface AuthScreenProps {
  onAuthenticated: (user: User) => void;
  sessionNotice?: string | null;
}

const PIPELINE_STEPS = [
  'Business Description & Website Crawl',
  'Editable Ideal Customer Profile (ICP)',
  'Legitimate Lead Discovery & Enrichment',
  'Evidence-Backed Opportunity Intelligence',
  'Multi-Tone Pitch Studio & Approved Outreach',
];

export const AuthScreen: React.FC<AuthScreenProps> = ({ onAuthenticated, sessionNotice }) => {
  const [mode, setMode] = useState<'login' | 'register'>('register');
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const res =
        mode === 'register'
          ? await api.register({ email, password, full_name: fullName })
          : await api.login({ email, password });
      saveTokens(res.access_token, res.refresh_token);
      onAuthenticated(res.user);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to authenticate.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#FAF9F6] flex flex-col lg:flex-row">
      {/* Left Editorial Column */}
      <div className="relative lg:w-[54%] px-5 py-7 sm:px-8 sm:py-8 lg:px-14 lg:py-10 flex flex-col justify-between overflow-hidden border-b lg:border-b-0 lg:border-r border-[#E6E4DD] bg-white">
        <div
          className="pointer-events-none absolute -top-24 left-0 right-0 h-80 opacity-65"
          style={{
            background:
              'radial-gradient(ellipse at 25% 10%, #FEF3C7 0%, #E0F2FE 42%, transparent 75%)',
          }}
        />
        <div className="relative z-10">
          <div className="inline-flex items-center gap-2.5 mb-7">
            <div className="w-8 h-8 rounded-lg bg-[#1C1B18] text-[#FAF9F6] flex items-center justify-center font-headline font-bold text-sm">
              LP
            </div>
            <span className="font-headline font-semibold text-lg tracking-tight text-[#1C1B18]">
              LeadPulse
            </span>
            <span className="px-2 py-0.5 rounded-full text-[10px] font-mono font-medium bg-[#ECFDF5] text-[#065F46]">
              V1.0 Workspace
            </span>
          </div>

          <p className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-medium bg-[#F4F4F0] text-[#1C1B18] mb-4">
            <Sparkles className="w-3.5 h-3.5 text-[#006D4B]" />
            Opportunity-First B2B Revenue Intelligence
          </p>

          <h1 className="font-headline text-3xl lg:text-4xl font-semibold tracking-tight text-[#1C1B18] leading-[1.14] max-w-xl mb-3">
            Turn your website into qualified prospects, real buying reasons, and tailored outreach.
          </h1>
          <p className="text-sm text-[#5C605C] max-w-lg leading-relaxed mb-6">
            An isolated, provider-independent workspace engineered for truthful data provenance,
            cloud LLM flexibility, and explicit human approval at every critical step.
          </p>

          <div className="bg-[#FAF9F6] border border-[#E6E4DD] rounded-2xl p-5 max-w-lg space-y-2.5">
            <p className="text-[11px] font-mono uppercase tracking-wider text-[#5C605C]">
              End-to-End Intelligence Pipeline
            </p>
            {PIPELINE_STEPS.map((label, idx) => (
              <div key={label} className="flex items-center gap-3">
                <span className="w-5 h-5 rounded-full bg-white border border-[#E6E4DD] text-[11px] font-mono font-semibold flex items-center justify-center text-[#1C1B18]">
                  {idx + 1}
                </span>
                <span className="text-xs font-medium text-[#1C1B18]">{label}</span>
              </div>
            ))}
          </div>
        </div>

        <div className="relative z-10 mt-6 flex flex-wrap items-center gap-5 text-xs text-[#5C605C]">
          <span className="inline-flex items-center gap-1.5">
            <Lock className="w-3.5 h-3.5 text-[#1C1B18]" /> AES-256-GCM API Key Vault
          </span>
          <span className="inline-flex items-center gap-1.5">
            <ShieldCheck className="w-3.5 h-3.5 text-[#006D4B]" /> SSRF &amp; Suppression Guardrails
          </span>
          <span className="inline-flex items-center gap-1.5">
            <CheckCircle2 className="w-3.5 h-3.5 text-[#0053DC]" /> Zero Docker / Zero Redis Required
          </span>
        </div>
      </div>

      {/* Right Auth Form Column */}
      <div className="flex-1 flex items-center justify-center px-4 sm:px-6 py-8 sm:py-12">
        <div className="w-full max-w-md bg-white border border-[#E6E4DD] rounded-2xl p-6 sm:p-8 shadow-[0_1px_12px_rgba(28,27,24,0.04)]">
          <div className="flex items-center gap-1 p-1 rounded-full bg-[#F4F4F0] mb-7">
            <button
              type="button"
              onClick={() => {
                setMode('register');
                setError(null);
              }}
              className={`flex-1 py-1.5 rounded-full text-xs font-medium transition-all ${
                mode === 'register'
                  ? 'bg-[#1C1B18] text-white shadow-sm'
                  : 'text-[#5C605C] hover:text-[#1C1B18]'
              }`}
            >
              Create Account
            </button>
            <button
              type="button"
              onClick={() => {
                setMode('login');
                setError(null);
              }}
              className={`flex-1 py-1.5 rounded-full text-xs font-medium transition-all ${
                mode === 'login'
                  ? 'bg-[#1C1B18] text-white shadow-sm'
                  : 'text-[#5C605C] hover:text-[#1C1B18]'
              }`}
            >
              Sign In
            </button>
          </div>

          <h2 className="font-headline text-xl font-semibold text-[#1C1B18] mb-1">
            {mode === 'register' ? 'Initialize your workspace' : 'Welcome back'}
          </h2>
          <p className="text-xs text-[#5C605C] mb-6">
            {mode === 'register'
              ? 'The first registered user becomes workspace admin. All project data stays isolated.'
              : 'Sign in with your LeadPulse credentials to access your projects.'}
          </p>

          {sessionNotice && !error && (
            <div className="mb-4 px-3.5 py-2.5 rounded-lg bg-[#FFFBEB] border border-[#FCD34D] text-xs text-[#92400E]">
              {sessionNotice}
            </div>
          )}

          {error && (
            <div className="mb-4 px-3.5 py-2.5 rounded-lg bg-[#FFF4F1] border border-[#F5C2B4] text-xs text-[#9E422C]">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            {mode === 'register' && (
              <div>
                <label className="block text-xs font-medium text-[#1C1B18] mb-1.5">Full Name</label>
                <input
                  type="text"
                  required
                  minLength={2}
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="Alex Mercer"
                  className="w-full h-10 px-3.5 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-sm text-[#1C1B18] focus:outline-none focus:border-[#1C1B18] transition-colors"
                />
              </div>
            )}

            <div>
              <label className="block text-xs font-medium text-[#1C1B18] mb-1.5">Work Email</label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@company.com"
                className="w-full h-10 px-3.5 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-sm text-[#1C1B18] focus:outline-none focus:border-[#1C1B18] transition-colors"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-[#1C1B18] mb-1.5">Password</label>
              <input
                type="password"
                required
                minLength={8}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="At least 8 characters"
                className="w-full h-10 px-3.5 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-sm text-[#1C1B18] focus:outline-none focus:border-[#1C1B18] transition-colors"
              />
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full h-10 rounded-full bg-[#1C1B18] text-[#FAF9F6] text-xs font-medium inline-flex items-center justify-center gap-2 hover:opacity-90 disabled:opacity-60 transition-opacity"
            >
              <span>{loading ? 'Authenticating...' : mode === 'register' ? 'Create Workspace' : 'Sign In'}</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </form>
        </div>
      </div>
    </div>
  );
};
