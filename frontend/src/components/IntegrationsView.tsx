import React, { useEffect, useState } from 'react';
import {
  CheckCircle2,
  Cloud,
  Cpu,
  Edit3,
  Globe,
  KeyRound,
  Loader2,
  Mail,
  Plus,
  Sparkles,
  Star,
  Trash2,
  X,
  XCircle,
} from 'lucide-react';
import { api, ApiError } from '../api/client';
import type {
  AIProviderCatalogItem,
  AITestResult,
  IntegrationConfig,
  Project,
  SMTPTestResult,
} from '../types/api';

interface IntegrationsViewProps {
  activeProject: Project | null;
  onUpdated: () => void;
}

const DISCOVERY_VERIFICATION_SLOTS: {
  provider: string;
  category: 'discovery' | 'verification';
  name: string;
  desc: string;
}[] = [
  {
    provider: 'google_places',
    category: 'discovery',
    name: 'Google Places API (New)',
    desc: 'Places Text Search v1 for local & B2B location discovery.',
  },
  {
    provider: 'apollo',
    category: 'discovery',
    name: 'Apollo.io API',
    desc: 'B2B organization & firmographic search with employee sizing.',
  },
  {
    provider: 'serper_search',
    category: 'discovery',
    name: 'Serper Search API',
    desc: 'Google organic business search discovery adapter.',
  },
  {
    provider: 'hunter',
    category: 'verification',
    name: 'Hunter.io API',
    desc: 'Domain email discovery & provider-level verification.',
  },
  {
    provider: 'zerobounce',
    category: 'verification',
    name: 'ZeroBounce API',
    desc: 'Provider-level email deliverability verification.',
  },
];

const BUILTIN_DISCOVERY_VERIFICATION_IDS = new Set(
  DISCOVERY_VERIFICATION_SLOTS.map((s) => s.provider),
);

function slugifyProvider(name: string): string {
  const cleaned = name
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '_')
    .replace(/^_+|_+$/g, '');
  return cleaned ? `custom_${cleaned.slice(0, 48)}` : `custom_${Date.now()}`;
}

export const IntegrationsView: React.FC<IntegrationsViewProps> = ({
  activeProject,
  onUpdated,
}) => {
  const [catalog, setCatalog] = useState<AIProviderCatalogItem[]>([]);
  const [configs, setConfigs] = useState<IntegrationConfig[]>([]);
  const [selectedId, setSelectedId] = useState<string>('nvidia');

  // AI multi-profile state
  const [editingAiConfigId, setEditingAiConfigId] = useState<string | null>(null);
  const [creatingNewAiProfile, setCreatingNewAiProfile] = useState(false);
  const [displayNameInput, setDisplayNameInput] = useState('');
  const [apiKeyInput, setApiKeyInput] = useState('');
  const [modelInput, setModelInput] = useState('');
  const [baseUrlInput, setBaseUrlInput] = useState('');
  const [setAsDefaultInput, setSetAsDefaultInput] = useState(true);
  const [saving, setSaving] = useState(false);
  const [testing, setTesting] = useState(false);
  const [testResult, setTestResult] = useState<AITestResult | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [aiError, setAiError] = useState<string | null>(null);

  // Custom Discovery / Verification vault state
  const [showCustomVaultForm, setShowCustomVaultForm] = useState(false);
  const [editingCustomId, setEditingCustomId] = useState<string | null>(null);
  const [customName, setCustomName] = useState('');
  const [customCategory, setCustomCategory] = useState<'discovery' | 'verification'>('discovery');
  const [customBaseUrl, setCustomBaseUrl] = useState('');
  const [customAuthMode, setCustomAuthMode] = useState<'bearer' | 'x_api_key' | 'query_param'>('bearer');
  const [customApiKey, setCustomApiKey] = useState('');
  const [customBusy, setCustomBusy] = useState(false);
  const [customMsg, setCustomMsg] = useState<string | null>(null);

  // Project SMTP server manager state
  const [smtpFormOpen, setSmtpFormOpen] = useState(false);
  const [editingSmtpId, setEditingSmtpId] = useState<string | null>(null);
  const [smtpLabel, setSmtpLabel] = useState('');
  const [smtpHost, setSmtpHost] = useState('');
  const [smtpPort, setSmtpPort] = useState('587');
  const [smtpSecurity, setSmtpSecurity] = useState<'starttls' | 'ssl' | 'none'>('starttls');
  const [smtpUser, setSmtpUser] = useState('');
  const [smtpFromName, setSmtpFromName] = useState('');
  const [smtpFromEmail, setSmtpFromEmail] = useState('');
  const [smtpPassword, setSmtpPassword] = useState('');
  const [smtpAsDefault, setSmtpAsDefault] = useState(true);
  const [smtpBusy, setSmtpBusy] = useState(false);
  const [smtpTesting, setSmtpTesting] = useState(false);
  const [smtpTestRes, setSmtpTestRes] = useState<SMTPTestResult | null>(null);
  const [smtpMsg, setSmtpMsg] = useState<string | null>(null);

  useEffect(() => {
    void api.getAICatalog().then((items) => {
      setCatalog(items);
      if (items.length > 0 && !items.some((i) => i.id === selectedId)) {
        setSelectedId(items[0].id);
      }
    });
  }, []);

  const refreshIntegrations = async (projectId: string) => {
    const next = await api.listIntegrations(projectId);
    setConfigs(next);
    return next;
  };

  useEffect(() => {
    if (!activeProject) {
      setConfigs([]);
      return;
    }
    void refreshIntegrations(activeProject.id);
    setSmtpFormOpen(false);
    setEditingSmtpId(null);
    setShowCustomVaultForm(false);
    setEditingCustomId(null);
  }, [activeProject?.id]);

  const selectedCatalog = catalog.find((c) => c.id === selectedId);
  const aiConfigsAll = configs.filter((c) => c.category === 'ai');
  const providerAiProfiles = aiConfigsAll.filter((c) => c.provider === selectedId);
  const activeEditingAi = providerAiProfiles.find((c) => c.id === editingAiConfigId) ?? null;

  const customVaultEntries = configs.filter(
    (c) =>
      (c.category === 'discovery' || c.category === 'verification') &&
      !BUILTIN_DISCOVERY_VERIFICATION_IDS.has(c.provider),
  );
  const smtpServers = configs.filter((c) => c.category === 'email' && c.provider === 'smtp');

  // Hydrate AI editor when switching providers or profiles
  useEffect(() => {
    if (!selectedCatalog) return;
    if (creatingNewAiProfile) return;

    const target =
      providerAiProfiles.find((c) => c.id === editingAiConfigId) ??
      providerAiProfiles.find((c) => c.is_default) ??
      providerAiProfiles[0] ??
      null;

    if (target) {
      setEditingAiConfigId(target.id);
      const cfg = target.config_json ?? {};
      setDisplayNameInput(target.display_name || selectedCatalog.name);
      setModelInput(
        typeof cfg.model === 'string' && cfg.model ? cfg.model : selectedCatalog.default_model,
      );
      setBaseUrlInput(
        typeof cfg.base_url === 'string' && cfg.base_url
          ? cfg.base_url
          : selectedCatalog.default_base_url ?? '',
      );
      setSetAsDefaultInput(Boolean(target.is_default));
    } else {
      setEditingAiConfigId(null);
      setDisplayNameInput(selectedCatalog.name);
      setModelInput(selectedCatalog.default_model);
      setBaseUrlInput(selectedCatalog.default_base_url ?? '');
      setSetAsDefaultInput(aiConfigsAll.length === 0);
    }
    setApiKeyInput('');
    setTestResult(null);
    setMessage(null);
    setAiError(null);
  }, [selectedId, selectedCatalog?.id, configs.length, creatingNewAiProfile]);

  const startNewAiProfile = () => {
    if (!selectedCatalog) return;
    setCreatingNewAiProfile(true);
    setEditingAiConfigId(null);
    setDisplayNameInput(`${selectedCatalog.name} #${providerAiProfiles.length + 1}`);
    setModelInput(selectedCatalog.default_model);
    setBaseUrlInput(selectedCatalog.default_base_url ?? '');
    setApiKeyInput('');
    setSetAsDefaultInput(true);
    setTestResult(null);
    setMessage(null);
    setAiError(null);
  };

  const selectAiProfileForEdit = (profile: IntegrationConfig) => {
    setCreatingNewAiProfile(false);
    setEditingAiConfigId(profile.id);
    const cfg = profile.config_json ?? {};
    setDisplayNameInput(profile.display_name || selectedCatalog?.name || profile.provider);
    setModelInput(String(cfg.model ?? selectedCatalog?.default_model ?? ''));
    setBaseUrlInput(String(cfg.base_url ?? selectedCatalog?.default_base_url ?? ''));
    setSetAsDefaultInput(Boolean(profile.is_default));
    setApiKeyInput('');
    setTestResult(null);
    setMessage(null);
    setAiError(null);
  };

  if (!activeProject) {
    return (
      <div className="bg-white border border-[#E6E4DD] rounded-2xl p-8 text-center">
        <p className="font-headline text-sm font-semibold text-[#1C1B18]">
          Select or create a project first
        </p>
        <p className="text-xs text-[#5C605C] mt-1">
          API keys, multiple AI models, SMTP servers, and custom vault keys are encrypted per project workspace.
        </p>
      </div>
    );
  }

  const handleSaveAi = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedCatalog) return;
    setSaving(true);
    setMessage(null);
    setAiError(null);
    const payload = {
      category: 'ai' as const,
      display_name: displayNameInput.trim() || `${selectedCatalog.name} (${modelInput.trim()})`,
      api_key: apiKeyInput.trim() || undefined,
      config_json: {
        model: modelInput.trim() || selectedCatalog.default_model,
        base_url: baseUrlInput.trim() || undefined,
      },
      is_active: true,
      is_default: setAsDefaultInput,
    };

    try {
      let saved: IntegrationConfig;
      if (creatingNewAiProfile || !activeEditingAi) {
        saved = await api.createIntegration(activeProject.id, selectedCatalog.id, payload);
        setCreatingNewAiProfile(false);
      } else {
        saved = await api.updateIntegrationById(activeProject.id, activeEditingAi.id, payload);
      }
      await refreshIntegrations(activeProject.id);
      setEditingAiConfigId(saved.id);
      setApiKeyInput('');
      setMessage(
        `Saved AI profile "${saved.display_name}" (${String(saved.config_json?.model ?? '')}) encrypted with AES-256-GCM.`,
      );
      onUpdated();
    } catch (err) {
      setAiError(err instanceof ApiError ? err.message : 'Failed to save AI profile.');
    } finally {
      setSaving(false);
    }
  };

  const handleSetDefaultConfig = async (configId: string, label: string) => {
    setMessage(null);
    setAiError(null);
    try {
      await api.setDefaultIntegration(activeProject.id, configId);
      await refreshIntegrations(activeProject.id);
      setMessage(`Set "${label}" as the active project default.`);
      onUpdated();
    } catch (err) {
      setAiError(err instanceof ApiError ? err.message : 'Failed to switch default profile.');
    }
  };

  const handleDeleteAiProfile = async (configId: string) => {
    await api.deleteIntegrationById(activeProject.id, configId);
    if (editingAiConfigId === configId) {
      setEditingAiConfigId(null);
    }
    setCreatingNewAiProfile(false);
    await refreshIntegrations(activeProject.id);
    onUpdated();
  };

  const handleTestAi = async () => {
    if (!selectedCatalog) return;
    setTesting(true);
    setTestResult(null);
    try {
      const res = await api.testAIConnection(activeProject.id, {
        provider: selectedCatalog.id,
        config_id: !creatingNewAiProfile && activeEditingAi ? activeEditingAi.id : undefined,
        model: modelInput.trim() || selectedCatalog.default_model,
        api_key: apiKeyInput.trim() || undefined,
        base_url: baseUrlInput.trim() || undefined,
      });
      setTestResult(res);
      await refreshIntegrations(activeProject.id);
    } finally {
      setTesting(false);
    }
  };

  // Custom Discovery & Verification Vault handlers
  const openNewCustomVault = () => {
    setShowCustomVaultForm(true);
    setEditingCustomId(null);
    setCustomName('');
    setCustomCategory('discovery');
    setCustomBaseUrl('');
    setCustomAuthMode('bearer');
    setCustomApiKey('');
    setCustomMsg(null);
  };

  const openEditCustomVault = (entry: IntegrationConfig) => {
    setShowCustomVaultForm(true);
    setEditingCustomId(entry.id);
    const cfg = entry.config_json ?? {};
    setCustomName(entry.display_name || entry.provider);
    setCustomCategory(entry.category === 'verification' ? 'verification' : 'discovery');
    setCustomBaseUrl(String(cfg.base_url ?? ''));
    setCustomAuthMode((cfg.auth_mode as 'bearer' | 'x_api_key' | 'query_param') || 'bearer');
    setCustomApiKey('');
    setCustomMsg(null);
  };

  const handleSaveCustomVault = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!customName.trim()) return;
    if (!editingCustomId && !customApiKey.trim()) {
      setCustomMsg('Please enter an API key when adding a new vault entry.');
      return;
    }
    setCustomBusy(true);
    setCustomMsg(null);
    try {
      const payload = {
        category: customCategory,
        display_name: customName.trim(),
        api_key: customApiKey.trim() || undefined,
        config_json: {
          base_url: customBaseUrl.trim() || undefined,
          auth_mode: customAuthMode,
        },
        is_active: true,
      };
      if (editingCustomId) {
        await api.updateIntegrationById(activeProject.id, editingCustomId, payload);
        setCustomMsg(`Updated "${customName.trim()}" cleanly.`);
      } else {
        const provSlug = slugifyProvider(customName);
        await api.createIntegration(activeProject.id, provSlug, payload);
        setCustomMsg(`Added "${customName.trim()}" to encrypted project vault.`);
      }
      await refreshIntegrations(activeProject.id);
      setShowCustomVaultForm(false);
      setEditingCustomId(null);
      setCustomApiKey('');
      onUpdated();
    } catch (err) {
      setCustomMsg(err instanceof ApiError ? err.message : 'Failed saving custom vault entry.');
    } finally {
      setCustomBusy(false);
    }
  };

  // SMTP Server handlers
  const openNewSmtp = () => {
    setSmtpFormOpen(true);
    setEditingSmtpId(null);
    setSmtpLabel(`SMTP Server #${smtpServers.length + 1}`);
    setSmtpHost('');
    setSmtpPort('587');
    setSmtpSecurity('starttls');
    setSmtpUser('');
    setSmtpFromName(activeProject.name);
    setSmtpFromEmail('');
    setSmtpPassword('');
    setSmtpAsDefault(smtpServers.length === 0);
    setSmtpTestRes(null);
    setSmtpMsg(null);
  };

  const openEditSmtp = (row: IntegrationConfig) => {
    const cfg = row.config_json ?? {};
    setSmtpFormOpen(true);
    setEditingSmtpId(row.id);
    setSmtpLabel(row.display_name || 'SMTP Server');
    setSmtpHost(String(cfg.host ?? ''));
    setSmtpPort(String(cfg.port ?? '587'));
    setSmtpSecurity(
      (cfg.security as 'starttls' | 'ssl' | 'none') ||
        (Number(cfg.port) === 465 ? 'ssl' : cfg.use_tls === false ? 'none' : 'starttls'),
    );
    setSmtpUser(String(cfg.username ?? ''));
    setSmtpFromName(String(cfg.from_name ?? activeProject.name));
    setSmtpFromEmail(String(cfg.from_email ?? cfg.username ?? ''));
    setSmtpPassword('');
    setSmtpAsDefault(Boolean(row.is_default));
    setSmtpTestRes(null);
    setSmtpMsg(null);
  };

  const handleSaveSmtp = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!smtpHost.trim()) return;
    setSmtpBusy(true);
    setSmtpMsg(null);
    try {
      const portNum = Number(smtpPort) || (smtpSecurity === 'ssl' ? 465 : 587);
      const payload = {
        category: 'email' as const,
        display_name: smtpLabel.trim() || smtpHost.trim(),
        api_key: smtpPassword.trim() || undefined,
        config_json: {
          host: smtpHost.trim(),
          port: portNum,
          username: smtpUser.trim(),
          from_name: smtpFromName.trim() || activeProject.name,
          from_email: smtpFromEmail.trim() || smtpUser.trim(),
          security: smtpSecurity,
          use_tls: smtpSecurity === 'starttls',
        },
        is_active: true,
        is_default: smtpAsDefault,
      };
      if (editingSmtpId) {
        await api.updateIntegrationById(activeProject.id, editingSmtpId, payload);
        setSmtpMsg('Updated SMTP server details cleanly.');
      } else {
        await api.createIntegration(activeProject.id, 'smtp', payload);
        setSmtpMsg('Added SMTP server to project Outreach Vault.');
      }
      await refreshIntegrations(activeProject.id);
      setSmtpPassword('');
      setSmtpFormOpen(false);
      setEditingSmtpId(null);
      onUpdated();
    } catch (err) {
      setSmtpMsg(err instanceof ApiError ? err.message : 'Failed saving SMTP configuration.');
    } finally {
      setSmtpBusy(false);
    }
  };

  const handleTestSmtp = async () => {
    if (!smtpHost.trim()) return;
    setSmtpTesting(true);
    setSmtpTestRes(null);
    try {
      const res = await api.testSMTPConnection(activeProject.id, {
        config_id: editingSmtpId || undefined,
        host: smtpHost.trim(),
        port: Number(smtpPort) || 587,
        username: smtpUser.trim(),
        password: smtpPassword.trim() || undefined,
        security: smtpSecurity,
      });
      setSmtpTestRes(res);
      await refreshIntegrations(activeProject.id);
    } catch (err) {
      setSmtpTestRes({
        ok: false,
        latency_ms: 0,
        message: err instanceof ApiError ? err.message : 'SMTP test failed.',
      });
    } finally {
      setSmtpTesting(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-headline text-2xl font-semibold text-[#1C1B18] tracking-tight">
          Integrations &amp; Online AI Providers
        </h1>
        <p className="text-xs text-[#5C605C] mt-1">
          Configure multiple LLMs per provider (including NVIDIA NIM, OpenRouter, Gemini, Groq), custom Discovery/Verification APIs, and SMTP mail servers for{' '}
          <span className="font-semibold text-[#1C1B18]">{activeProject.name}</span>.
        </p>
      </div>

      {/* Saved Active Project AI Model Switcher */}
      {aiConfigsAll.length > 0 && (
        <div className="bg-white border border-[#E6E4DD] rounded-2xl p-4 space-y-2.5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="text-xs font-semibold text-[#1C1B18]">
              Configured Project AI Models ({aiConfigsAll.length}) — Switch Active Default Anytime
            </span>
            <span className="text-[11px] font-mono text-[#5C605C]">
              Active Default powers Website Intel, ICP, Opportunities &amp; Pitch Studio
            </span>
          </div>
          <div className="flex flex-wrap gap-2">
            {aiConfigsAll.map((cfg) => {
              const modelName = String(cfg.config_json?.model ?? 'default');
              return (
                <div
                  key={cfg.id}
                  className={`inline-flex items-center gap-2 px-3 py-1.5 rounded-xl border text-xs ${
                    cfg.is_default
                      ? 'bg-[#ECFDF5] border-[#10B981]/50 text-[#065F46]'
                      : 'bg-[#FAF9F6] border-[#E6E4DD] text-[#1C1B18]'
                  }`}
                >
                  <button
                    type="button"
                    onClick={() => {
                      setSelectedId(cfg.provider);
                      selectAiProfileForEdit(cfg);
                    }}
                    className="font-medium hover:underline text-left"
                  >
                    {cfg.display_name || cfg.provider}{' '}
                    <span className="font-mono text-[10px] opacity-80">({modelName})</span>
                  </button>
                  {cfg.is_default ? (
                    <span className="px-1.5 py-0.5 rounded bg-[#10B981] text-white font-mono text-[9px] uppercase">
                      Default
                    </span>
                  ) : (
                    <button
                      type="button"
                      onClick={() => void handleSetDefaultConfig(cfg.id, cfg.display_name)}
                      className="px-2 py-0.5 rounded bg-white border border-[#E6E4DD] text-[10px] font-mono text-[#1C1B18] hover:border-[#1C1B18]"
                    >
                      Use Default
                    </button>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* Provider Selector Column */}
        <div className="lg:col-span-5 space-y-2.5">
          {catalog.map((item) => {
            const matches = aiConfigsAll.filter((c) => c.provider === item.id);
            const hasDefault = matches.some((m) => m.is_default);
            const active = selectedId === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => {
                  setCreatingNewAiProfile(false);
                  setSelectedId(item.id);
                }}
                className={`w-full text-left p-4 rounded-2xl border transition-all ${
                  active
                    ? 'bg-white border-[#1C1B18] shadow-sm'
                    : 'bg-white/70 border-[#E6E4DD] hover:bg-white'
                }`}
              >
                <div className="flex items-center justify-between gap-2 mb-1">
                  <div className="flex items-center gap-2 min-w-0">
                    {item.mode === 'cloud' ? (
                      <Cloud className="w-4 h-4 text-[#0053DC] shrink-0" />
                    ) : (
                      <Cpu className="w-4 h-4 text-[#5C605C] shrink-0" />
                    )}
                    <span className="font-headline text-sm font-semibold text-[#1C1B18] truncate">
                      {item.name}
                    </span>
                  </div>
                  <span
                    className={`px-2 py-0.5 rounded-full text-[10px] font-mono whitespace-nowrap shrink-0 ${
                      matches.length > 0
                        ? hasDefault
                          ? 'bg-[#D1FAE5] text-[#065F46] font-semibold'
                          : 'bg-[#E6F4EE] text-[#006D4B]'
                        : 'bg-[#F4F4F0] text-[#5C605C]'
                    }`}
                  >
                    {matches.length > 1
                      ? `${matches.length} MODELS`
                      : matches.length === 1
                      ? hasDefault
                        ? 'DEFAULT'
                        : 'CONFIGURED'
                      : item.mode === 'cloud'
                      ? 'CLOUD API'
                      : 'OPTIONAL LOCAL'}
                  </span>
                </div>
                <p className="text-xs text-[#5C605C]">{item.free_tier_note}</p>
              </button>
            );
          })}
        </div>

        {/* Selected Provider Multi-Profile Editor + Vaults */}
        <div className="lg:col-span-7 space-y-6">
          {selectedCatalog && (
            <div className="bg-white border border-[#E6E4DD] rounded-2xl p-5 sm:p-6 space-y-5">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2">
                    <Sparkles className="w-4 h-4 text-[#006D4B]" />
                    <h2 className="font-headline text-base font-semibold text-[#1C1B18]">
                      {selectedCatalog.name}
                    </h2>
                  </div>
                  <p className="text-xs text-[#5C605C] mt-1">{selectedCatalog.free_tier_note}</p>
                </div>
                <div className="flex items-center gap-3">
                  <button
                    type="button"
                    onClick={startNewAiProfile}
                    className="px-3 py-1.5 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs font-medium text-[#1C1B18] hover:border-[#1C1B18] inline-flex items-center gap-1 whitespace-nowrap"
                  >
                    <Plus className="w-3.5 h-3.5" />
                    Add Another Model
                  </button>
                  <a
                    href={selectedCatalog.docs_url}
                    target="_blank"
                    rel="noreferrer"
                    className="text-xs font-medium text-[#0053DC] hover:underline shrink-0"
                  >
                    Docs →
                  </a>
                </div>
              </div>

              {/* Saved profiles list for THIS provider */}
              {providerAiProfiles.length > 0 && (
                <div className="space-y-2">
                  <p className="text-[10px] font-mono uppercase tracking-wider text-[#5C605C]">
                    Saved {selectedCatalog.name} Profiles ({providerAiProfiles.length})
                  </p>
                  <div className="space-y-2">
                    {providerAiProfiles.map((prof) => {
                      const isSelected = !creatingNewAiProfile && activeEditingAi?.id === prof.id;
                      const profModel = String(prof.config_json?.model ?? '');
                      return (
                        <div
                          key={prof.id}
                          className={`p-3 rounded-xl border flex flex-wrap items-center justify-between gap-2 text-xs ${
                            isSelected
                              ? 'bg-[#FAF9F6] border-[#1C1B18]'
                              : 'bg-white border-[#E6E4DD]'
                          }`}
                        >
                          <div className="min-w-0">
                            <div className="flex flex-wrap items-center gap-1.5">
                              <span className="font-semibold text-[#1C1B18]">{prof.display_name}</span>
                              <span className="px-1.5 py-0.5 rounded bg-[#EDEEEA] font-mono text-[10px]">
                                {profModel || 'default'}
                              </span>
                              {prof.is_default && (
                                <span className="px-1.5 py-0.5 rounded-full bg-[#ECFDF5] text-[#065F46] font-mono text-[9px] uppercase">
                                  Active Default
                                </span>
                              )}
                            </div>
                            <div className="text-[11px] font-mono text-[#5C605C] mt-0.5 flex flex-wrap items-center gap-2.5">
                              <span>
                                Key: {prof.has_api_key ? prof.masked_api_key : 'None saved'}
                              </span>
                              {prof.last_test_status && (
                                <span
                                  className={
                                    prof.last_test_status === 'passed'
                                      ? 'text-[#006D4B]'
                                      : 'text-[#9E422C]'
                                  }
                                >
                                  Test: {prof.last_test_status}
                                </span>
                              )}
                            </div>
                          </div>

                          <div className="flex items-center gap-1.5 shrink-0">
                            <button
                              type="button"
                              onClick={() => selectAiProfileForEdit(prof)}
                              className="px-2.5 py-1 rounded-lg border border-[#E6E4DD] bg-white text-[11px] font-medium hover:bg-[#F4F4F0]"
                            >
                              Edit
                            </button>
                            {!prof.is_default && (
                              <button
                                type="button"
                                onClick={() => void handleSetDefaultConfig(prof.id, prof.display_name)}
                                className="px-2.5 py-1 rounded-lg border border-[#10B981]/40 bg-[#ECFDF5] text-[11px] font-medium text-[#065F46] inline-flex items-center gap-1"
                              >
                                <Star className="w-3 h-3" />
                                Default
                              </button>
                            )}
                            <button
                              type="button"
                              onClick={() => void handleDeleteAiProfile(prof.id)}
                              className="p-1.5 rounded-lg text-[#5C605C] hover:text-[#991B1B] hover:bg-[#FEF2F2]"
                              title="Remove profile"
                            >
                              <Trash2 className="w-3.5 h-3.5" />
                            </button>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>
              )}

              <form onSubmit={handleSaveAi} className="space-y-4 pt-1 border-t border-[#F4F4F0]">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold text-[#1C1B18]">
                    {creatingNewAiProfile || !activeEditingAi
                      ? `New ${selectedCatalog.name} Profile`
                      : `Editing: ${activeEditingAi.display_name}`}
                  </span>
                  {creatingNewAiProfile && providerAiProfiles.length > 0 && (
                    <button
                      type="button"
                      onClick={() => {
                        setCreatingNewAiProfile(false);
                        setEditingAiConfigId(providerAiProfiles[0].id);
                      }}
                      className="text-[11px] text-[#5C605C] hover:text-[#1C1B18] underline"
                    >
                      Cancel New Profile
                    </button>
                  )}
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div>
                    <label className="block text-xs font-medium text-[#1C1B18] mb-1">
                      Profile Label
                    </label>
                    <input
                      type="text"
                      value={displayNameInput}
                      onChange={(e) => setDisplayNameInput(e.target.value)}
                      placeholder={`e.g., ${selectedCatalog.name} — Kimi K3.1 Pro`}
                      className="w-full h-9 px-3 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs focus:outline-none focus:border-[#1C1B18]"
                    />
                  </div>

                  <div>
                    <label className="block text-xs font-medium text-[#1C1B18] mb-1">
                      API Key{' '}
                      {!creatingNewAiProfile && activeEditingAi?.has_api_key
                        ? '(blank keeps stored key)'
                        : ''}
                    </label>
                    <div className="relative">
                      <KeyRound className="w-3.5 h-3.5 text-[#5C605C] absolute left-3 top-1/2 -translate-y-1/2" />
                      <input
                        type="password"
                        value={apiKeyInput}
                        onChange={(e) => setApiKeyInput(e.target.value)}
                        placeholder={
                          selectedCatalog.requires_api_key
                            ? 'Paste API key (AES-256-GCM encrypted)'
                            : 'Optional key'
                        }
                        className="w-full h-9 pl-8 pr-3 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs font-mono focus:outline-none focus:border-[#1C1B18]"
                      />
                    </div>
                  </div>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div>
                    <label className="block text-xs font-medium text-[#1C1B18] mb-1">
                      Model Name (type any model or pick preset)
                    </label>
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

                <label className="flex items-center gap-2 text-xs text-[#1C1B18] cursor-pointer">
                  <input
                    type="checkbox"
                    checked={setAsDefaultInput}
                    onChange={(e) => setSetAsDefaultInput(e.target.checked)}
                  />
                  <span>Use this model profile as the Active Default for AI agents in this project</span>
                </label>

                {aiError && (
                  <div className="px-3.5 py-2.5 rounded-lg bg-[#FEF2F2] border border-[#EF4444]/30 text-xs text-[#991B1B]">
                    {aiError}
                  </div>
                )}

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

                <div className="flex flex-wrap items-center gap-2.5 pt-1">
                  <button
                    type="submit"
                    disabled={saving}
                    className="px-4 py-2 rounded-full text-xs font-medium bg-[#1C1B18] text-[#FAF9F6] hover:opacity-90 disabled:opacity-60"
                  >
                    {saving
                      ? 'Encrypting & Saving...'
                      : creatingNewAiProfile || !activeEditingAi
                      ? 'Add & Save AI Profile'
                      : 'Update AI Profile'}
                  </button>
                  <button
                    type="button"
                    disabled={testing}
                    onClick={handleTestAi}
                    className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full text-xs font-medium bg-white border border-[#E6E4DD] text-[#1C1B18] hover:bg-[#F4F4F0] disabled:opacity-60"
                  >
                    {testing && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                    <span>{testing ? 'Testing...' : 'Test Live Connection'}</span>
                  </button>
                </div>
              </form>
            </div>
          )}

          {/* Phase 3 Discovery & Verification Vault + Generic Custom Providers */}
          <div className="bg-white border border-[#E6E4DD] rounded-2xl p-5 sm:p-6 space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
              <div>
                <h3 className="font-headline text-sm font-semibold text-[#1C1B18]">
                  Discovery &amp; Verification Vault (Phase 3 Active)
                </h3>
                <p className="text-xs text-[#5C605C] mt-0.5">
                  Configure built-in providers or add ANY custom Discovery / Contact Verification API key per project.
                </p>
              </div>
              <div className="flex items-center gap-2 self-start sm:self-auto">
                <button
                  type="button"
                  onClick={openNewCustomVault}
                  className="px-3 py-1.5 rounded-lg bg-[#1C1B18] text-white text-xs font-medium hover:bg-[#33322D] inline-flex items-center gap-1 whitespace-nowrap"
                >
                  <Plus className="w-3.5 h-3.5" />
                  Add Custom API
                </button>
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
              {DISCOVERY_VERIFICATION_SLOTS.map((slot) => {
                const saved = configs.find((c) => c.provider === slot.provider);
                return (
                  <ProviderKeySlotCard
                    key={slot.provider}
                    projectId={activeProject.id}
                    slot={slot}
                    saved={saved}
                    onChanged={async () => {
                      await refreshIntegrations(activeProject.id);
                      onUpdated();
                    }}
                  />
                );
              })}
            </div>

            {/* Generic / Custom Discovery & Verification Keys */}
            <div className="pt-3 border-t border-[#E6E4DD] space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-xs font-semibold text-[#1C1B18] inline-flex items-center gap-1.5">
                  <Globe className="w-3.5 h-3.5 text-[#0053DC]" />
                  Custom / Generic Discovery &amp; Verification Keys ({customVaultEntries.length})
                </span>
                <span className="px-2 py-0.5 rounded-full text-[10px] font-mono bg-[#ECFDF5] text-[#065F46]">
                  AES-256-GCM ENCRYPTED
                </span>
              </div>

              {showCustomVaultForm && (
                <form
                  onSubmit={handleSaveCustomVault}
                  className="p-4 rounded-xl bg-[#FAF9F6] border border-[#1C1B18]/40 space-y-3 text-xs"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-[#1C1B18]">
                      {editingCustomId ? 'Edit Custom Vault Entry' : 'New Custom Discovery / Verification API'}
                    </span>
                    <button
                      type="button"
                      onClick={() => {
                        setShowCustomVaultForm(false);
                        setEditingCustomId(null);
                      }}
                      className="p-1 text-[#5C605C] hover:text-[#1C1B18]"
                    >
                      <X className="w-3.5 h-3.5" />
                    </button>
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    <div>
                      <label className="block text-[10px] font-mono uppercase text-[#5C605C] mb-1">
                        Provider Name *
                      </label>
                      <input
                        type="text"
                        required
                        value={customName}
                        onChange={(e) => setCustomName(e.target.value)}
                        placeholder="e.g., Tavily Search, Brave API, MillionVerifier"
                        className="w-full h-8 px-2.5 rounded-lg bg-white border border-[#E6E4DD] text-xs"
                      />
                    </div>
                    <div>
                      <label className="block text-[10px] font-mono uppercase text-[#5C605C] mb-1">
                        Vault Category
                      </label>
                      <select
                        value={customCategory}
                        onChange={(e) =>
                          setCustomCategory(e.target.value as 'discovery' | 'verification')
                        }
                        className="w-full h-8 px-2.5 rounded-lg bg-white border border-[#E6E4DD] text-xs"
                      >
                        <option value="discovery">Discovery Source API</option>
                        <option value="verification">Contact Verification API</option>
                      </select>
                    </div>
                    <div>
                      <label className="block text-[10px] font-mono uppercase text-[#5C605C] mb-1">
                        Endpoint Base URL (Optional)
                      </label>
                      <input
                        type="url"
                        value={customBaseUrl}
                        onChange={(e) => setCustomBaseUrl(e.target.value)}
                        placeholder="https://api.example.com/v1/search"
                        className="w-full h-8 px-2.5 rounded-lg bg-white border border-[#E6E4DD] text-xs font-mono"
                      />
                    </div>
                    <div>
                      <label className="block text-[10px] font-mono uppercase text-[#5C605C] mb-1">
                        Auth Method
                      </label>
                      <select
                        value={customAuthMode}
                        onChange={(e) =>
                          setCustomAuthMode(e.target.value as 'bearer' | 'x_api_key' | 'query_param')
                        }
                        className="w-full h-8 px-2.5 rounded-lg bg-white border border-[#E6E4DD] text-xs"
                      >
                        <option value="bearer">Header: Authorization Bearer</option>
                        <option value="x_api_key">Header: X-API-Key</option>
                        <option value="query_param">Query Param: ?api_key=</option>
                      </select>
                    </div>
                  </div>

                  <div>
                    <label className="block text-[10px] font-mono uppercase text-[#5C605C] mb-1">
                      API Key {editingCustomId ? '(leave blank to keep stored key)' : '*'}
                    </label>
                    <input
                      type="password"
                      value={customApiKey}
                      onChange={(e) => setCustomApiKey(e.target.value)}
                      placeholder="Paste API key (encrypted before DB write)"
                      className="w-full h-8 px-2.5 rounded-lg bg-white border border-[#E6E4DD] text-xs font-mono"
                    />
                  </div>

                  {customMsg && <p className="text-[11px] font-mono text-[#065F46]">{customMsg}</p>}

                  <div className="flex items-center gap-2">
                    <button
                      type="submit"
                      disabled={customBusy}
                      className="h-8 px-3.5 rounded-lg bg-[#1C1B18] text-white text-xs font-medium inline-flex items-center gap-1"
                    >
                      {customBusy && <Loader2 className="w-3 h-3 animate-spin" />}
                      {editingCustomId ? 'Save Changes' : 'Save Custom API Key'}
                    </button>
                  </div>
                </form>
              )}

              {customVaultEntries.length === 0 ? (
                <p className="text-[11px] text-[#5C605C] bg-[#FAF9F6] rounded-xl p-3 border border-dashed border-[#E6E4DD]">
                  Need Tavily, Brave Search, Clearbit, People Data Labs, NeverBounce, or MillionVerifier? Click{' '}
                  <strong>Add Custom API</strong> above to store &amp; reuse any Discovery or Verification key for this project.
                </p>
              ) : (
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                  {customVaultEntries.map((entry) => (
                    <div
                      key={entry.id}
                      className="p-3 rounded-xl bg-[#FAF9F6] border border-[#E6E4DD] flex items-start justify-between gap-2 text-xs"
                    >
                      <div className="min-w-0">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span className="font-semibold text-[#1C1B18]">
                            {entry.display_name || entry.provider}
                          </span>
                          <span className="px-1.5 py-0.5 rounded bg-[#EDEEEA] font-mono text-[9px] uppercase text-[#5C605C]">
                            {entry.category}
                          </span>
                        </div>
                        <p className="font-mono text-[10px] text-[#065F46] mt-0.5">
                          Key: {entry.has_api_key ? entry.masked_api_key : 'Unset'}
                        </p>
                        {typeof entry.config_json?.base_url === 'string' && entry.config_json.base_url && (
                          <p className="text-[10px] font-mono text-[#5C605C] truncate">
                            {entry.config_json.base_url}
                          </p>
                        )}
                      </div>
                      <div className="flex items-center gap-1 shrink-0">
                        <button
                          type="button"
                          onClick={() => openEditCustomVault(entry)}
                          className="p-1.5 rounded-lg border border-[#E6E4DD] bg-white text-[#5C605C] hover:text-[#1C1B18]"
                          title="Edit"
                        >
                          <Edit3 className="w-3 h-3" />
                        </button>
                        <button
                          type="button"
                          onClick={async () => {
                            await api.deleteIntegrationById(activeProject.id, entry.id);
                            await refreshIntegrations(activeProject.id);
                            onUpdated();
                          }}
                          className="p-1.5 rounded-lg border border-[#E6E4DD] bg-white text-[#5C605C] hover:text-[#991B1B]"
                          title="Delete"
                        >
                          <Trash2 className="w-3 h-3" />
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>

          {/* Phase 5 Email Outreach Delivery Vault + Project SMTP Server Manager */}
          <div className="bg-white border border-[#E6E4DD] rounded-2xl p-5 sm:p-6 space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
              <div>
                <h3 className="font-headline text-sm font-semibold text-[#1C1B18]">
                  Outreach Delivery Vault (Phase 5 Active)
                </h3>
                <p className="text-xs text-[#5C605C] mt-0.5">
                  Configure encrypted Gmail OAuth2, Outlook Graph, or editable per-project SMTP mail servers.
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
              ].map((slot) => {
                const saved = configs.find((c) => c.provider === slot.provider);
                return (
                  <ProviderKeySlotCard
                    key={slot.provider}
                    projectId={activeProject.id}
                    slot={slot}
                    saved={saved}
                    onChanged={async () => {
                      await refreshIntegrations(activeProject.id);
                      onUpdated();
                    }}
                  />
                );
              })}
            </div>

            {/* Project SMTP Mail Servers Sub-Section */}
            <div className="pt-3 border-t border-[#E6E4DD] space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h4 className="text-xs font-semibold text-[#1C1B18] inline-flex items-center gap-1.5">
                    <Mail className="w-3.5 h-3.5 text-[#0053DC]" />
                    Project SMTP Mail Servers ({smtpServers.length})
                  </h4>
                  <p className="text-[11px] text-[#5C605C]">
                    Edit host, port, TLS/SSL mode, username, or sender address anytime without re-typing passwords.
                  </p>
                </div>
                <button
                  type="button"
                  onClick={openNewSmtp}
                  className="px-3 py-1.5 rounded-lg bg-[#1C1B18] text-white text-xs font-medium hover:bg-[#33322D] inline-flex items-center gap-1 whitespace-nowrap"
                >
                  <Plus className="w-3.5 h-3.5" />
                  Add SMTP Server
                </button>
              </div>

              {smtpServers.length > 0 && (
                <div className="space-y-2">
                  {smtpServers.map((srv) => {
                    const cfg = srv.config_json ?? {};
                    return (
                      <div
                        key={srv.id}
                        className="p-3 rounded-xl bg-[#FAF9F6] border border-[#E6E4DD] flex flex-wrap items-center justify-between gap-2 text-xs"
                      >
                        <div className="min-w-0">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="font-semibold text-[#1C1B18]">
                              {srv.display_name || 'SMTP Server'}
                            </span>
                            <span className="px-1.5 py-0.5 rounded bg-white border border-[#E6E4DD] font-mono text-[10px]">
                              {String(cfg.host || 'no-host')}:{String(cfg.port || 587)} (
                              {String(cfg.security || 'starttls').toUpperCase()})
                            </span>
                            {srv.is_default && (
                              <span className="px-1.5 py-0.5 rounded-full bg-[#ECFDF5] text-[#065F46] font-mono text-[9px] uppercase">
                                Default
                              </span>
                            )}
                          </div>
                          <p className="text-[11px] font-mono text-[#5C605C] mt-0.5">
                            User: {String(cfg.username || '—')} · From:{' '}
                            {String(cfg.from_email || cfg.username || 'project default')} · Password:{' '}
                            {srv.has_api_key ? 'Encrypted' : 'None'}
                          </p>
                        </div>

                        <div className="flex items-center gap-1.5 shrink-0">
                          <button
                            type="button"
                            onClick={() => openEditSmtp(srv)}
                            className="px-2.5 py-1 rounded-lg border border-[#E6E4DD] bg-white text-[11px] font-medium hover:bg-[#F4F4F0] inline-flex items-center gap-1"
                          >
                            <Edit3 className="w-3 h-3" />
                            Edit
                          </button>
                          {!srv.is_default && (
                            <button
                              type="button"
                              onClick={() =>
                                void handleSetDefaultConfig(srv.id, srv.display_name || 'SMTP Server')
                              }
                              className="px-2 py-1 rounded-lg border border-[#10B981]/40 bg-[#ECFDF5] text-[11px] font-medium text-[#065F46]"
                            >
                              Set Default
                            </button>
                          )}
                          <button
                            type="button"
                            onClick={async () => {
                              await api.deleteIntegrationById(activeProject.id, srv.id);
                              await refreshIntegrations(activeProject.id);
                              onUpdated();
                            }}
                            className="p-1.5 rounded-lg border border-[#E6E4DD] bg-white text-[#5C605C] hover:text-[#991B1B]"
                            title="Delete SMTP server"
                          >
                            <Trash2 className="w-3 h-3" />
                          </button>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}

              {smtpFormOpen && (
                <form
                  onSubmit={handleSaveSmtp}
                  className="p-4 rounded-xl bg-[#FAF9F6] border border-[#1C1B18]/40 space-y-3 text-xs"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-[#1C1B18]">
                      {editingSmtpId ? `Edit SMTP Server (${smtpLabel})` : 'Configure Project SMTP Server'}
                    </span>
                    <button
                      type="button"
                      onClick={() => {
                        setSmtpFormOpen(false);
                        setEditingSmtpId(null);
                      }}
                      className="p-1 text-[#5C605C] hover:text-[#1C1B18]"
                    >
                      <X className="w-3.5 h-3.5" />
                    </button>
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
                    <div className="sm:col-span-2">
                      <label className="block text-[10px] font-mono uppercase text-[#5C605C] mb-1">
                        Server Label
                      </label>
                      <input
                        type="text"
                        value={smtpLabel}
                        onChange={(e) => setSmtpLabel(e.target.value)}
                        placeholder="e.g., Zoho Mail / Gmail Workspace"
                        className="w-full h-8 px-2.5 rounded-lg bg-white border border-[#E6E4DD] text-xs"
                      />
                    </div>
                    <div>
                      <label className="block text-[10px] font-mono uppercase text-[#5C605C] mb-1">
                        Encryption
                      </label>
                      <select
                        value={smtpSecurity}
                        onChange={(e) => setSmtpSecurity(e.target.value as 'starttls' | 'ssl' | 'none')}
                        className="w-full h-8 px-2 rounded-lg bg-white border border-[#E6E4DD] text-xs font-mono"
                      >
                        <option value="starttls">STARTTLS (587)</option>
                        <option value="ssl">SSL / TLS (465)</option>
                        <option value="none">Plain (25)</option>
                      </select>
                    </div>
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
                    <div className="sm:col-span-2">
                      <label className="block text-[10px] font-mono uppercase text-[#5C605C] mb-1">
                        SMTP Host *
                      </label>
                      <input
                        type="text"
                        required
                        value={smtpHost}
                        onChange={(e) => setSmtpHost(e.target.value)}
                        placeholder="smtp.gmail.com or smtp.zoho.in"
                        className="w-full h-8 px-2.5 rounded-lg bg-white border border-[#E6E4DD] text-xs font-mono"
                      />
                    </div>
                    <div>
                      <label className="block text-[10px] font-mono uppercase text-[#5C605C] mb-1">
                        Port *
                      </label>
                      <input
                        type="number"
                        min={1}
                        max={65535}
                        required
                        value={smtpPort}
                        onChange={(e) => setSmtpPort(e.target.value)}
                        className="w-full h-8 px-2.5 rounded-lg bg-white border border-[#E6E4DD] text-xs font-mono"
                      />
                    </div>
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                    <div>
                      <label className="block text-[10px] font-mono uppercase text-[#5C605C] mb-1">
                        SMTP Username
                      </label>
                      <input
                        type="text"
                        value={smtpUser}
                        onChange={(e) => setSmtpUser(e.target.value)}
                        placeholder="you@yourdomain.com"
                        className="w-full h-8 px-2.5 rounded-lg bg-white border border-[#E6E4DD] text-xs font-mono"
                      />
                    </div>
                    <div>
                      <label className="block text-[10px] font-mono uppercase text-[#5C605C] mb-1">
                        Password / App Password {editingSmtpId ? '(blank keeps stored)' : ''}
                      </label>
                      <input
                        type="password"
                        value={smtpPassword}
                        onChange={(e) => setSmtpPassword(e.target.value)}
                        placeholder="App password (encrypted in NeonDB)"
                        className="w-full h-8 px-2.5 rounded-lg bg-white border border-[#E6E4DD] text-xs font-mono"
                      />
                    </div>
                    <div>
                      <label className="block text-[10px] font-mono uppercase text-[#5C605C] mb-1">
                        Default From Name
                      </label>
                      <input
                        type="text"
                        value={smtpFromName}
                        onChange={(e) => setSmtpFromName(e.target.value)}
                        className="w-full h-8 px-2.5 rounded-lg bg-white border border-[#E6E4DD] text-xs"
                      />
                    </div>
                    <div>
                      <label className="block text-[10px] font-mono uppercase text-[#5C605C] mb-1">
                        Default From Email
                      </label>
                      <input
                        type="email"
                        value={smtpFromEmail}
                        onChange={(e) => setSmtpFromEmail(e.target.value)}
                        placeholder="sender@yourdomain.com"
                        className="w-full h-8 px-2.5 rounded-lg bg-white border border-[#E6E4DD] text-xs font-mono"
                      />
                    </div>
                  </div>

                  <label className="flex items-center gap-2 text-xs text-[#1C1B18] cursor-pointer">
                    <input
                      type="checkbox"
                      checked={smtpAsDefault}
                      onChange={(e) => setSmtpAsDefault(e.target.checked)}
                    />
                    <span>Set as Active Default SMTP server for this project</span>
                  </label>

                  {smtpMsg && <p className="text-[11px] font-mono text-[#065F46]">{smtpMsg}</p>}
                  {smtpTestRes && (
                    <div
                      className={`p-2.5 rounded-lg border text-[11px] ${
                        smtpTestRes.ok
                          ? 'bg-[#ECFDF5] border-[#10B981]/30 text-[#065F46]'
                          : 'bg-[#FEF2F2] border-[#EF4444]/30 text-[#991B1B]'
                      }`}
                    >
                      <strong>{smtpTestRes.ok ? 'Passed' : 'Failed'}</strong> ({smtpTestRes.latency_ms} ms):{' '}
                      {smtpTestRes.message}
                    </div>
                  )}

                  <div className="flex flex-wrap items-center gap-2">
                    <button
                      type="submit"
                      disabled={smtpBusy || !smtpHost.trim()}
                      className="h-8 px-3.5 rounded-lg bg-[#1C1B18] text-white text-xs font-medium inline-flex items-center gap-1 disabled:opacity-40"
                    >
                      {smtpBusy && <Loader2 className="w-3 h-3 animate-spin" />}
                      {editingSmtpId ? 'Update SMTP Server' : 'Save SMTP Server'}
                    </button>
                    <button
                      type="button"
                      disabled={smtpTesting || !smtpHost.trim()}
                      onClick={() => void handleTestSmtp()}
                      className="h-8 px-3 rounded-lg border border-[#E6E4DD] bg-white text-xs font-medium text-[#1C1B18] hover:bg-[#FAF9F6] inline-flex items-center gap-1 disabled:opacity-40"
                    >
                      {smtpTesting && <Loader2 className="w-3 h-3 animate-spin" />}
                      Test SMTP Connection
                    </button>
                  </div>
                </form>
              )}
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
  const [busy, setBusy] = useState(false);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  useEffect(() => {
    setKeyDraft('');
    setStatusMsg(null);
  }, [projectId, saved?.id]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!keyDraft.trim()) return;
    setBusy(true);
    setStatusMsg(null);
    try {
      await api.upsertIntegration(projectId, slot.provider, {
        category: slot.category,
        display_name: slot.name,
        api_key: keyDraft.trim(),
        config_json: saved?.config_json ?? {},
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
    if (!saved) return;
    setBusy(true);
    setStatusMsg(null);
    try {
      await api.deleteIntegrationById(projectId, saved.id);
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
