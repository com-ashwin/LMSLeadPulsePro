import React, { useEffect, useState } from 'react';
import { CheckCircle2, Cloud, Cpu, KeyRound, Loader2, Shield, Sparkles, XCircle } from 'lucide-react';
import { api } from '../api/client';
import type {
  AIProviderCatalogItem,
  AITestResult,
  IntegrationConfig,
  Project,
} from '../types/api';

interface IntegrationsViewProps {
  activeProject: Project | null;
  onUpdated: () => void;
}

export const IntegrationsView: React.FC<IntegrationsViewProps> = ({
  activeProject,
  onUpdated,
}) => {
  const [catalog, setCatalog] = useState<AIProviderCatalogItem[]>([]);
  const [configs, setConfigs] = useState<IntegrationConfig[]>([]);
  const [selectedId, setSelectedId] = useState<string>('gemini');
  const [apiKeyInput, setApiKeyInput] = useState('');
  const [modelInput, setModelInput] = useState('');
  const [baseUrlInput, setBaseUrlInput] = useState('');
  const [saving, setSaving] = useState(false);
  const [testing, setTesting] = useState(false);
  const [testResult, setTestResult] = useState<AITestResult | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  useEffect(() => {
    void api.getAICatalog().then(setCatalog);
  }, []);

  useEffect(() => {
    if (!activeProject) {
      setConfigs([]);
      return;
    }
    void api.listIntegrations(activeProject.id).then(setConfigs);
  }, [activeProject]);

  const selectedCatalog = catalog.find((c) => c.id === selectedId);
  const existingConfig = configs.find((c) => c.provider === selectedId);

  useEffect(() => {
    if (!selectedCatalog) return;
    const savedCfg = existingConfig?.config_json ?? {};
    setModelInput(
      typeof savedCfg.model === 'string' && savedCfg.model
        ? savedCfg.model
        : selectedCatalog.default_model,
    );
    setBaseUrlInput(
      typeof savedCfg.base_url === 'string' && savedCfg.base_url
        ? savedCfg.base_url
        : selectedCatalog.default_base_url ?? '',
    );
    setApiKeyInput('');
    setTestResult(null);
    setMessage(null);
  }, [selectedId, selectedCatalog, existingConfig?.id]);

  if (!activeProject) {
    return (
      <div className="bg-white border border-[#E6E4DD] rounded-2xl p-8 text-center">
        <p className="font-headline text-sm font-semibold text-[#1C1B18]">
          Select or create a project first
        </p>
        <p className="text-xs text-[#5C605C] mt-1">
          API keys and AI provider settings are encrypted and isolated per project workspace.
        </p>
      </div>
    );
  }

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedCatalog) return;
    setSaving(true);
    setMessage(null);
    try {
      await api.upsertIntegration(activeProject.id, selectedCatalog.id, {
        category: 'ai',
        display_name: selectedCatalog.name,
        api_key: apiKeyInput.trim() || undefined,
        config_json: {
          model: modelInput.trim() || selectedCatalog.default_model,
          base_url: baseUrlInput.trim() || undefined,
        },
        is_active: true,
      });
      const updated = await api.listIntegrations(activeProject.id);
      setConfigs(updated);
      setApiKeyInput('');
      setMessage(`Saved ${selectedCatalog.name} configuration (encrypted with AES-256-GCM).`);
      onUpdated();
    } finally {
      setSaving(false);
    }
  };

  const handleTest = async () => {
    if (!selectedCatalog) return;
    setTesting(true);
    setTestResult(null);
    try {
      const res = await api.testAIConnection(activeProject.id, {
        provider: selectedCatalog.id,
        model: modelInput.trim() || selectedCatalog.default_model,
        api_key: apiKeyInput.trim() || undefined,
        base_url: baseUrlInput.trim() || undefined,
      });
      setTestResult(res);
      const updated = await api.listIntegrations(activeProject.id);
      setConfigs(updated);
    } finally {
      setTesting(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-headline text-2xl font-semibold text-[#1C1B18] tracking-tight">
          Integrations &amp; Online AI Providers
        </h1>
        <p className="text-xs text-[#5C605C] mt-1">
          Configure online cloud LLMs (no local GPU or Ollama needed) with AES-256-GCM encrypted key storage for{' '}
          <span className="font-semibold text-[#1C1B18]">{activeProject.name}</span>.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* Provider Selector Column */}
        <div className="lg:col-span-5 space-y-2.5">
          {catalog.map((item) => {
            const saved = configs.find((c) => c.provider === item.id);
            const active = selectedId === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => setSelectedId(item.id)}
                className={`w-full text-left p-4 rounded-2xl border transition-all ${
                  active
                    ? 'bg-white border-[#1C1B18] shadow-sm'
                    : 'bg-white/70 border-[#E6E4DD] hover:bg-white'
                }`}
              >
                <div className="flex items-center justify-between gap-2 mb-1">
                  <div className="flex items-center gap-2">
                    {item.mode === 'cloud' ? (
                      <Cloud className="w-4 h-4 text-[#0053DC]" />
                    ) : (
                      <Cpu className="w-4 h-4 text-[#5C605C]" />
                    )}
                    <span className="font-headline text-sm font-semibold text-[#1C1B18]">
                      {item.name}
                    </span>
                  </div>
                  <span
                    className={`px-2 py-0.5 rounded-full text-[10px] font-mono ${
                      saved?.has_api_key || (saved && !item.requires_api_key)
                        ? 'bg-[#E6F4EE] text-[#006D4B]'
                        : 'bg-[#F4F4F0] text-[#5C605C]'
                    }`}
                  >
                    {saved ? 'CONFIGURED' : item.mode === 'cloud' ? 'CLOUD API' : 'OPTIONAL LOCAL'}
                  </span>
                </div>
                <p className="text-xs text-[#5C605C]">{item.free_tier_note}</p>
              </button>
            );
          })}
        </div>

        {/* Selected Provider Editor */}
        <div className="lg:col-span-7 space-y-6">
          {selectedCatalog && (
            <div className="bg-white border border-[#E6E4DD] rounded-2xl p-6 space-y-5">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2">
                    <Sparkles className="w-4 h-4 text-[#006D4B]" />
                    <h2 className="font-headline text-base font-semibold text-[#1C1B18]">
                      {selectedCatalog.name}
                    </h2>
                  </div>
                  <p className="text-xs text-[#5C605C] mt-1">{selectedCatalog.free_tier_note}</p>
                </div>
                <a
                  href={selectedCatalog.docs_url}
                  target="_blank"
                  rel="noreferrer"
                  className="text-xs font-medium text-[#0053DC] hover:underline shrink-0"
                >
                  Provider Docs →
                </a>
              </div>

              {existingConfig && (
                <div className="flex flex-wrap items-center justify-between gap-2 px-3.5 py-2.5 rounded-xl bg-[#FAF9F6] border border-[#E6E4DD] text-xs">
                  <span className="inline-flex items-center gap-1.5 text-[#1C1B18]">
                    <Shield className="w-3.5 h-3.5 text-[#006D4B]" />
                    Stored Key:{' '}
                    <code className="font-mono">
                      {existingConfig.has_api_key ? existingConfig.masked_api_key : 'None saved'}
                    </code>
                  </span>
                  {existingConfig.last_test_status && (
                    <span
                      className={`font-mono text-[11px] ${
                        existingConfig.last_test_status === 'passed'
                          ? 'text-[#006D4B]'
                          : 'text-[#9E422C]'
                      }`}
                    >
                      Last test: {existingConfig.last_test_status}
                    </span>
                  )}
                </div>
              )}

              <form onSubmit={handleSave} className="space-y-4">
                <div>
                  <label className="block text-xs font-medium text-[#1C1B18] mb-1">
                    API Key {existingConfig?.has_api_key ? '(leave blank to keep stored key)' : ''}
                  </label>
                  <div className="relative">
                    <KeyRound className="w-3.5 h-3.5 text-[#5C605C] absolute left-3 top-1/2 -translate-y-1/2" />
                    <input
                      type="password"
                      value={apiKeyInput}
                      onChange={(e) => setApiKeyInput(e.target.value)}
                      placeholder={
                        selectedCatalog.requires_api_key
                          ? 'Paste API key (encrypted before DB write)'
                          : 'Optional for local / custom endpoints'
                      }
                      className="w-full h-9 pl-8 pr-3 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs font-mono focus:outline-none focus:border-[#1C1B18]"
                    />
                  </div>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div>
                    <label className="block text-xs font-medium text-[#1C1B18] mb-1">Model</label>
                    <input
                      type="text"
                      value={modelInput}
                      onChange={(e) => setModelInput(e.target.value)}
                      list="suggested-models"
                      className="w-full h-9 px-3 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs font-mono focus:outline-none focus:border-[#1C1B18]"
                    />
                    <datalist id="suggested-models">
                      {selectedCatalog.suggested_models.map((m) => (
                        <option key={m} value={m} />
                      ))}
                    </datalist>
                  </div>

                  <div>
                    <label className="block text-xs font-medium text-[#1C1B18] mb-1">
                      Base URL (if applicable)
                    </label>
                    <input
                      type="text"
                      value={baseUrlInput}
                      onChange={(e) => setBaseUrlInput(e.target.value)}
                      placeholder={selectedCatalog.default_base_url ?? 'Provider default endpoint'}
                      className="w-full h-9 px-3 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs font-mono focus:outline-none focus:border-[#1C1B18]"
                    />
                  </div>
                </div>

                {message && (
                  <div className="px-3.5 py-2.5 rounded-lg bg-[#E6F4EE] border border-[#A7DFC8] text-xs text-[#006D4B]">
                    {message}
                  </div>
                )}

                {testResult && (
                  <div
                    className={`px-3.5 py-3 rounded-xl border text-xs flex items-start gap-2.5 ${
                      testResult.ok
                        ? 'bg-[#E6F4EE] border-[#A7DFC8] text-[#006D4B]'
                        : 'bg-[#FFF4F1] border-[#F5C2B4] text-[#9E422C]'
                    }`}
                  >
                    {testResult.ok ? (
                      <CheckCircle2 className="w-4 h-4 shrink-0 mt-0.5" />
                    ) : (
                      <XCircle className="w-4 h-4 shrink-0 mt-0.5" />
                    )}
                    <div>
                      <p className="font-semibold">
                        {testResult.ok ? 'Live connection passed' : 'Connection test failed'} (
                        {testResult.latency_ms} ms)
                      </p>
                      <p className="mt-0.5">{testResult.message}</p>
                      {testResult.sample_output && (
                        <p className="mt-1 font-mono text-[11px]">
                          Output: {testResult.sample_output}
                        </p>
                      )}
                    </div>
                  </div>
                )}

                <div className="flex flex-wrap items-center gap-2.5 pt-2">
                  <button
                    type="submit"
                    disabled={saving}
                    className="px-4 py-2 rounded-full text-xs font-medium bg-[#1C1B18] text-[#FAF9F6] hover:opacity-90 disabled:opacity-60"
                  >
                    {saving ? 'Encrypting & Saving...' : 'Save Configuration'}
                  </button>
                  <button
                    type="button"
                    disabled={testing}
                    onClick={handleTest}
                    className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full text-xs font-medium bg-white border border-[#E6E4DD] text-[#1C1B18] hover:bg-[#F4F4F0] disabled:opacity-60"
                  >
                    {testing && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                    <span>{testing ? 'Testing...' : 'Test Live Connection'}</span>
                  </button>
                </div>
              </form>
            </div>
          )}

          {/* Phase 3 Discovery & Verification Provider Vault */}
          <div className="bg-white border border-[#E6E4DD] rounded-2xl p-6 space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
              <div>
                <h3 className="font-headline text-sm font-semibold text-[#1C1B18]">
                  Discovery &amp; Verification Vault (Phase 3 Active)
                </h3>
                <p className="text-xs text-[#5C605C] mt-0.5">
                  OpenStreetMap Overpass &amp; Syntax/DNS-MX checks work free out of the box. Add optional API keys below to unlock paid enrichment &amp; search sources.
                </p>
              </div>
              <span className="px-2.5 py-1 rounded-full text-[10px] font-mono bg-[#ECFDF5] text-[#065F46] shrink-0 self-start">
                AES-256-GCM ENCRYPTED
              </span>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
              {[
                {
                  provider: 'google_places',
                  category: 'discovery' as const,
                  name: 'Google Places API (New)',
                  desc: 'Places Text Search v1 for local & B2B location discovery.',
                },
                {
                  provider: 'apollo',
                  category: 'discovery' as const,
                  name: 'Apollo.io API',
                  desc: 'B2B organization & firmographic search with employee sizing.',
                },
                {
                  provider: 'serper_search',
                  category: 'discovery' as const,
                  name: 'Serper Search API',
                  desc: 'Google organic business search discovery adapter.',
                },
                {
                  provider: 'hunter',
                  category: 'verification' as const,
                  name: 'Hunter.io API',
                  desc: 'Domain email discovery & provider-level verification.',
                },
                {
                  provider: 'zerobounce',
                  category: 'verification' as const,
                  name: 'ZeroBounce API',
                  desc: 'Provider-level email deliverability verification.',
                },
              ].map((slot) => {
                const saved = configs.find((c) => c.provider === slot.provider);
                return (
                  <ProviderKeySlotCard
                    key={slot.provider}
                    projectId={activeProject.id}
                    slot={slot}
                    saved={saved}
                    onChanged={async () => {
                      const next = await api.listIntegrations(activeProject.id);
                      setConfigs(next);
                      onUpdated();
                    }}
                  />
                );
              })}
            </div>
          </div>

          {/* Phase 5 Email Outreach Delivery Vault */}
          <div className="bg-white border border-[#E6E4DD] rounded-2xl p-6 space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
              <div>
                <h3 className="font-headline text-sm font-semibold text-[#1C1B18]">
                  Outreach Delivery Vault (Phase 5 Active)
                </h3>
                <p className="text-xs text-[#5C605C] mt-0.5">
                  Configure encrypted Gmail OAuth2, Microsoft Outlook Graph, or SMTP credentials for automated campaigns alongside Manual Outreach.
                </p>
              </div>
              <span className="px-2.5 py-1 rounded-full text-[10px] font-mono bg-[#ECFDF5] text-[#065F46] shrink-0 self-start">
                APPROVAL-GATED
              </span>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
              {[
                {
                  provider: 'gmail_oauth',
                  category: 'email' as const,
                  name: 'Gmail OAuth2 API',
                  desc: 'Google Workspace users/me/messages/send bearer or refresh token.',
                },
                {
                  provider: 'outlook_oauth',
                  category: 'email' as const,
                  name: 'Microsoft Outlook Graph OAuth2',
                  desc: 'Microsoft Graph /v1.0/me/sendMail OAuth2 access token.',
                },
                {
                  provider: 'smtp',
                  category: 'email' as const,
                  name: 'Encrypted SMTP Mailbox',
                  desc: 'Custom SMTP/STARTTLS server (smtp.gmail.com, Zoho, Amazon SES, etc.).',
                },
              ].map((slot) => {
                const saved = configs.find((c) => c.provider === slot.provider);
                return (
                  <ProviderKeySlotCard
                    key={slot.provider}
                    projectId={activeProject.id}
                    slot={slot}
                    saved={saved}
                    onChanged={async () => {
                      const next = await api.listIntegrations(activeProject.id);
                      setConfigs(next);
                      onUpdated();
                    }}
                  />
                );
              })}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

const ProviderKeySlotCard: React.FC<{
  projectId: string;
  slot: {
    provider: string;
    category: 'discovery' | 'verification' | 'email';
    name: string;
    desc: string;
  };
  saved?: IntegrationConfig;
  onChanged: () => Promise<void>;
}> = ({ projectId, slot, saved, onChanged }) => {
  const [keyDraft, setKeyDraft] = useState('');
  const [smtpHost, setSmtpHost] = useState(String(saved?.config_json?.host ?? ''));
  const [smtpPort, setSmtpPort] = useState(String(saved?.config_json?.port ?? '587'));
  const [smtpUser, setSmtpUser] = useState(String(saved?.config_json?.username ?? ''));
  const [busy, setBusy] = useState(false);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!keyDraft.trim()) return;
    setBusy(true);
    setStatusMsg(null);
    try {
      const cfgJson: Record<string, unknown> =
        slot.provider === 'smtp'
          ? {
              host: smtpHost.trim(),
              port: Number(smtpPort) || 587,
              username: smtpUser.trim(),
              use_tls: true,
            }
          : {};
      await api.upsertIntegration(projectId, slot.provider, {
        category: slot.category,
        display_name: slot.name,
        api_key: keyDraft.trim(),
        config_json: cfgJson,
        is_active: true,
      });
      setKeyDraft('');
      setStatusMsg('Encrypted & saved');
      await onChanged();
    } catch {
      setStatusMsg('Save failed');
    } finally {
      setBusy(false);
    }
  };

  const handleRemove = async () => {
    setBusy(true);
    setStatusMsg(null);
    try {
      await api.deleteIntegration(projectId, slot.provider);
      setStatusMsg('Key removed');
      await onChanged();
    } catch {
      setStatusMsg('Remove failed');
    } finally {
      setBusy(false);
    }
  };

  return (
    <form
      onSubmit={handleSave}
      className="p-3.5 rounded-xl bg-[#FAF9F6] border border-[#E6E4DD] space-y-2.5"
    >
      <div className="flex items-start justify-between gap-2">
        <div>
          <span className="font-semibold text-[#1C1B18] block">{slot.name}</span>
          <span className="text-[11px] text-[#5C605C]">{slot.desc}</span>
        </div>
        {saved?.has_api_key ? (
          <span className="px-2 py-0.5 rounded-full text-[10px] font-mono bg-[#ECFDF5] text-[#065F46] shrink-0">
            {saved.masked_api_key || 'SET'}
          </span>
        ) : (
          <span className="px-2 py-0.5 rounded-full text-[10px] font-mono bg-[#EDEEEA] text-[#5C605C] shrink-0">
            OPTIONAL
          </span>
        )}
      </div>

      {slot.provider === 'smtp' && (
        <div className="grid grid-cols-3 gap-1.5">
          <input
            type="text"
            value={smtpHost}
            onChange={(e) => setSmtpHost(e.target.value)}
            placeholder="smtp.host.com"
            className="col-span-2 h-8 px-2 rounded-lg bg-white border border-[#E6E4DD] text-[11px] font-mono"
          />
          <input
            type="text"
            value={smtpPort}
            onChange={(e) => setSmtpPort(e.target.value)}
            placeholder="587"
            className="h-8 px-2 rounded-lg bg-white border border-[#E6E4DD] text-[11px] font-mono"
          />
          <input
            type="text"
            value={smtpUser}
            onChange={(e) => setSmtpUser(e.target.value)}
            placeholder="SMTP username"
            className="col-span-3 h-8 px-2 rounded-lg bg-white border border-[#E6E4DD] text-[11px] font-mono"
          />
        </div>
      )}

      <div className="flex items-center gap-1.5">
        <input
          type="password"
          value={keyDraft}
          onChange={(e) => setKeyDraft(e.target.value)}
          placeholder={saved?.has_api_key ? 'Replace encrypted API key...' : 'Paste API key...'}
          className="flex-1 min-w-0 h-8 px-2.5 rounded-lg bg-white border border-[#E6E4DD] text-[11px] font-mono text-[#1C1B18] focus:outline-none focus:border-[#1C1B18]"
        />
        <button
          type="submit"
          disabled={busy || !keyDraft.trim()}
          className="h-8 px-3 rounded-lg bg-[#1C1B18] text-white text-[11px] font-medium hover:bg-[#33322D] disabled:opacity-40 shrink-0"
        >
          Save
        </button>
        {saved?.has_api_key && (
          <button
            type="button"
            disabled={busy}
            onClick={() => void handleRemove()}
            className="h-8 px-2.5 rounded-lg border border-[#E6E4DD] bg-white text-[11px] text-[#991B1B] hover:bg-[#FEF2F2] shrink-0"
          >
            Clear
          </button>
        )}
      </div>
      {statusMsg && <p className="text-[10px] font-mono text-[#5C605C]">{statusMsg}</p>}
    </form>
  );
};
