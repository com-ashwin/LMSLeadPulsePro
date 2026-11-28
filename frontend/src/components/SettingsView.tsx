import React, { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  CheckCircle2,
  Database,
  HardDrive,
  Loader2,
  Play,
  RefreshCw,
  ShieldAlert,
} from 'lucide-react';
import { api, ApiError } from '../api/client';
import type {
  AuditLog,
  BackgroundJob,
  DatabaseOverview,
  DatabaseTestResponse,
  HealthStatus,
  Project,
  User,
} from '../types/api';

interface SettingsViewProps {
  user: User;
  activeProject: Project | null;
  health: HealthStatus | null;
  onDatabaseChanged?: () => Promise<void>;
}

export const SettingsView: React.FC<SettingsViewProps> = ({
  user,
  activeProject,
  health,
  onDatabaseChanged,
}) => {
  const [jobs, setJobs] = useState<BackgroundJob[]>([]);
  const [logs, setLogs] = useState<AuditLog[]>([]);
  const [busy, setBusy] = useState(false);

  const [dbOverview, setDbOverview] = useState<DatabaseOverview | null>(null);
  const [selectedProvider, setSelectedProvider] = useState<string>('neondb');
  const [connectionUrl, setConnectionUrl] = useState<string>('');
  const [testingDb, setTestingDb] = useState(false);
  const [switchingDb, setSwitchingDb] = useState(false);
  const [dbTestResult, setDbTestResult] = useState<DatabaseTestResponse | null>(null);
  const [dbNotice, setDbNotice] = useState<string | null>(null);
  const [dbError, setDbError] = useState<string | null>(null);

  const loadDatabaseInfo = useCallback(async () => {
    try {
      const overview = await api.getDatabaseOverview();
      setDbOverview(overview);
      setSelectedProvider(overview.active.provider || 'neondb');
    } catch {
      // Ignore if endpoint is temporarily unavailable
    }
  }, []);

  const loadData = async () => {
    if (!activeProject) return;
    const [j, l] = await Promise.all([
      api.listJobs(activeProject.id),
      api.listAuditLogs(activeProject.id),
    ]);
    setJobs(j);
    setLogs(l);
  };

  useEffect(() => {
    void loadDatabaseInfo();
  }, [loadDatabaseInfo]);

  useEffect(() => {
    void loadData();
  }, [activeProject?.id]);

  const handleTestWorker = async () => {
    if (!activeProject) return;
    setBusy(true);
    try {
      await api.enqueuePingJob(activeProject.id);
      setTimeout(() => {
        void loadData();
        setBusy(false);
      }, 1700);
    } catch {
      setBusy(false);
    }
  };

  const handleTestDb = async () => {
    setTestingDb(true);
    setDbError(null);
    setDbNotice(null);
    setDbTestResult(null);
    try {
      const res = await api.testDatabaseConnection({
        provider: selectedProvider,
        connection_url: connectionUrl.trim() || undefined,
      });
      setDbTestResult(res);
    } catch (err) {
      setDbError(err instanceof ApiError ? err.message : 'Database connection check failed');
    } finally {
      setTestingDb(false);
    }
  };

  const handleSwitchDb = async (overrideProvider?: string) => {
    const target = overrideProvider ?? selectedProvider;
    setSwitchingDb(true);
    setDbError(null);
    setDbNotice(null);
    try {
      const res = await api.selectDatabaseProvider({
        provider: target,
        connection_url: overrideProvider ? undefined : connectionUrl.trim() || undefined,
        persist_to_env: true,
        create_schema: true,
      });
      setDbNotice(res.message);
      setConnectionUrl('');
      setDbTestResult(null);
      await loadDatabaseInfo();
      if (onDatabaseChanged) await onDatabaseChanged();
    } catch (err) {
      setDbError(err instanceof ApiError ? err.message : 'Database switch failed');
    } finally {
      setSwitchingDb(false);
    }
  };

  const selectedSpec = dbOverview?.providers.find((p) => p.id === selectedProvider);
  const selectedProfile = dbOverview?.configured_profiles[selectedProvider];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-headline text-2xl font-semibold text-[#1C1B18] tracking-tight">
          Settings, Pluggable Database &amp; Audit Trail
        </h1>
        <p className="text-xs text-[#5C605C] mt-1">
          Configure modular database backends (NeonDB primary, Supabase, Local Postgres, or Optional SQLite), test background workers, and inspect audit logs.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="bg-white border border-[#E6E4DD] rounded-2xl p-5 space-y-2 text-xs">
          <p className="text-[10px] font-mono uppercase tracking-wider text-[#5C605C]">Account</p>
          <p className="text-sm font-semibold text-[#1C1B18]">{user.full_name}</p>
          <p className="text-[#5C605C] font-mono">{user.email}</p>
          <p className="inline-block px-2 py-0.5 rounded bg-[#EDEEEA] text-[#1C1B18] font-mono uppercase text-[10px]">
            Role: {user.role}
          </p>
        </div>

        <div className="bg-white border border-[#E6E4DD] rounded-2xl p-5 space-y-2 text-xs">
          <p className="text-[10px] font-mono uppercase tracking-wider text-[#5C605C]">
            Active Database &amp; Runtime Status
          </p>
          <div className="flex flex-wrap items-center gap-2">
            <p className="text-sm font-semibold text-[#1C1B18]">
              {dbOverview?.active.provider_label ??
                health?.database.provider_label ??
                `Database: ${health?.database.dialect ?? 'connecting'}`}
            </p>
            <span
              className={`px-2 py-0.5 rounded-full text-[10px] font-mono ${
                health?.database.connected
                  ? 'bg-[#ECFDF5] text-[#065F46]'
                  : 'bg-[#FEF2F2] text-[#991B1B]'
              }`}
            >
              {health?.database.connected ? 'connected' : 'offline'}
            </span>
          </div>
          <p className="text-[#5C605C] font-mono text-[11px]">
            DB: {dbOverview?.active.database ?? health?.database.database_name ?? '—'} &middot; Host:{' '}
            {dbOverview?.active.host ?? health?.database.host ?? '—'}
          </p>
          <p className="text-[#006D4B] font-medium">
            Queue: {health?.worker.mode ?? 'db_backed_no_redis'} &middot; Docker/Redis Required: No
          </p>
        </div>
      </div>

      {/* Pluggable Database Architecture & Optional SQLite Switcher */}
      <div className="bg-white border border-[#E6E4DD] rounded-2xl p-6 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-start gap-2.5">
            <Database className="w-4 h-4 text-[#1C1B18] mt-0.5 shrink-0" />
            <div>
              <h2 className="font-headline text-base font-semibold text-[#1C1B18]">
                Pluggable Database Backend Manager
              </h2>
              <p className="text-xs text-[#5C605C] mt-0.5">
                Primary production uses cloud PostgreSQL (NeonDB). SQLite stays preserved as an optional toggle for admins, and future providers (Supabase, Local Postgres, Custom SQL, Firebase contract) plug in through the unified adapter registry.
              </p>
            </div>
          </div>

          {dbOverview?.is_admin && !dbOverview.serverless_readonly && (
            <div className="flex flex-wrap items-center gap-2 shrink-0">
              {dbOverview.configured_profiles.neondb?.configured &&
                dbOverview.active.provider !== 'neondb' && (
                  <button
                    type="button"
                    disabled={switchingDb}
                    onClick={() => void handleSwitchDb('neondb')}
                    className="h-8 px-3 rounded-lg bg-[#1C1B18] text-white text-[11px] font-medium hover:bg-[#33322D]"
                  >
                    Switch to NeonDB
                  </button>
                )}
              {dbOverview.active.provider !== 'sqlite' && (
                <button
                  type="button"
                  disabled={switchingDb}
                  onClick={() => void handleSwitchDb('sqlite')}
                  className="h-8 px-3 rounded-lg border border-[#E6E4DD] bg-[#FAF9F6] text-[11px] font-medium text-[#1C1B18] hover:bg-[#EDEEEA] inline-flex items-center gap-1.5"
                >
                  <HardDrive className="w-3.5 h-3.5" />
                  Use Optional SQLite
                </button>
              )}
            </div>
          )}
        </div>

        {dbError && (
          <div className="rounded-xl border border-[#EF4444]/30 bg-[#FEF2F2] p-3 text-xs text-[#991B1B]">
            {dbError}
          </div>
        )}
        {dbNotice && (
          <div className="rounded-xl border border-[#10B981]/30 bg-[#ECFDF5] p-3 text-xs text-[#065F46] flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 shrink-0" />
            <span>{dbNotice}</span>
          </div>
        )}
        {dbTestResult && (
          <div className="rounded-xl border border-[#10B981]/30 bg-[#ECFDF5] p-3 text-xs text-[#065F46]">
            {dbTestResult.message}
          </div>
        )}

        {dbOverview && (
          <>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2.5">
              {dbOverview.providers.map((spec) => {
                const isActive = dbOverview.active.provider === spec.id;
                const isSelected = selectedProvider === spec.id;
                const profile = dbOverview.configured_profiles[spec.id];
                return (
                  <button
                    key={spec.id}
                    type="button"
                    onClick={() => {
                      setSelectedProvider(spec.id);
                      setDbTestResult(null);
                      setDbError(null);
                      setDbNotice(null);
                    }}
                    className={`text-left p-3.5 rounded-xl border transition-all ${
                      isSelected
                        ? 'border-[#1C1B18] bg-[#FAF9F6]'
                        : 'border-[#E6E4DD] bg-white hover:border-[#C9C6BC]'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-semibold text-[#1C1B18]">{spec.name}</span>
                      {isActive ? (
                        <span className="px-2 py-0.5 rounded-full text-[10px] font-mono bg-[#ECFDF5] text-[#065F46] shrink-0">
                          ACTIVE
                        </span>
                      ) : spec.is_optional_fallback ? (
                        <span className="px-2 py-0.5 rounded-full text-[10px] font-mono bg-[#EDEEEA] text-[#5C605C] shrink-0">
                          OPTIONAL
                        </span>
                      ) : !spec.is_active_capable ? (
                        <span className="px-2 py-0.5 rounded-full text-[10px] font-mono bg-[#FFFBEB] text-[#92400E] shrink-0">
                          ADAPTER STUB
                        </span>
                      ) : profile?.configured ? (
                        <span className="px-2 py-0.5 rounded-full text-[10px] font-mono bg-[#EEF2FF] text-[#3730A3] shrink-0">
                          READY
                        </span>
                      ) : null}
                    </div>
                    <p className="text-[11px] text-[#5C605C] mt-1 leading-relaxed">{spec.notes}</p>
                  </button>
                );
              })}
            </div>

            {selectedSpec && (
              <div className="rounded-xl bg-[#FAF9F6] border border-[#E6E4DD] p-4 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                  <div>
                    <span className="font-semibold text-[#1C1B18]">{selectedSpec.name}</span>
                    <span className="text-[#5C605C] font-mono ml-2 text-[11px]">
                      Driver: {selectedSpec.driver} · Mode: {selectedSpec.backend_kind}
                    </span>
                  </div>
                  {selectedProfile?.configured && (
                    <span className="text-[11px] font-mono text-[#065F46]">
                      Preset ready ({selectedProfile.database})
                    </span>
                  )}
                </div>

                {!dbOverview.is_admin ? (
                  <p className="text-xs text-[#5C605C]">
                    Administrator privileges are required to test connections or switch active database providers.
                  </p>
                ) : !selectedSpec.is_active_capable ? (
                  <p className="text-xs text-[#92400E]">
                    Document/NoSQL contract (`DocumentDatabaseContract`) is scaffolded in the backend adapter registry so Firebase Firestore can be wired cleanly without changing business API routes.
                  </p>
                ) : (
                  <div className="space-y-2.5">
                    <div>
                      <label className="block text-[11px] font-mono uppercase tracking-wider text-[#5C605C] mb-1">
                        Connection String {selectedProfile?.configured ? '(Optional override — leave blank to use saved preset)' : ''}
                      </label>
                      <input
                        type="password"
                        value={connectionUrl}
                        onChange={(e) => setConnectionUrl(e.target.value)}
                        placeholder={selectedSpec.dsn_template}
                        className="w-full h-9 px-3 rounded-lg bg-white border border-[#E6E4DD] text-xs font-mono text-[#1C1B18] focus:outline-none focus:border-[#1C1B18]"
                      />
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                      <button
                        type="button"
                        disabled={testingDb}
                        onClick={() => void handleTestDb()}
                        className="h-9 px-3.5 rounded-lg border border-[#E6E4DD] bg-white text-xs font-medium text-[#1C1B18] hover:bg-[#F4F4F0] inline-flex items-center gap-1.5"
                      >
                        {testingDb && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                        Test Connection
                      </button>
                      {!dbOverview.serverless_readonly ? (
                        <button
                          type="button"
                          disabled={switchingDb}
                          onClick={() => void handleSwitchDb()}
                          className="h-9 px-4 rounded-lg bg-[#1C1B18] text-white text-xs font-medium hover:bg-[#33322D] inline-flex items-center gap-1.5"
                        >
                          {switchingDb && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                          Activate {selectedSpec.id === 'sqlite' ? 'Optional SQLite' : 'Database'}
                        </button>
                      ) : (
                        <span className="text-[11px] text-[#5C605C]">
                          Running in serverless mode (`VERCEL=1`): update `DB_PROVIDER` and `DATABASE_URL` in Vercel Environment Variables to switch deployments.
                        </span>
                      )}
                    </div>
                  </div>
                )}
              </div>
            )}
          </>
        )}
      </div>

      {activeProject && (
        <>
          <div className="bg-white border border-[#E6E4DD] rounded-2xl p-6 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-2">
                <Activity className="w-4 h-4 text-[#0053DC]" />
                <h2 className="font-headline text-base font-semibold text-[#1C1B18]">
                  DB-Backed Background Worker ({activeProject.name})
                </h2>
              </div>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => void loadData()}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-medium border border-[#E6E4DD] hover:bg-[#F4F4F0]"
                >
                  <RefreshCw className="w-3.5 h-3.5" />
                  <span>Refresh</span>
                </button>
                <button
                  type="button"
                  disabled={busy}
                  onClick={handleTestWorker}
                  className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-full text-xs font-medium bg-[#1C1B18] text-white hover:opacity-90 disabled:opacity-60"
                >
                  <Play className="w-3.5 h-3.5" />
                  <span>{busy ? 'Running Ping Job...' : 'Test Async Job'}</span>
                </button>
              </div>
            </div>

            {jobs.length === 0 ? (
              <p className="text-xs text-[#5C605C]">
                No background jobs recorded for this project yet. Click &ldquo;Test Async Job&rdquo; to verify worker execution.
              </p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-[#E6E4DD] text-[10px] font-mono uppercase text-[#5C605C]">
                      <th className="py-2 pr-4">Job Type</th>
                      <th className="py-2 pr-4">Status</th>
                      <th className="py-2 pr-4">Progress</th>
                      <th className="py-2">Created</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#F4F4F0]">
                    {jobs.map((j) => (
                      <tr key={j.id}>
                        <td className="py-2.5 pr-4 font-mono text-[#1C1B18]">{j.job_type}</td>
                        <td className="py-2.5 pr-4">
                          <span
                            className={`px-2 py-0.5 rounded-full text-[10px] font-mono ${
                              j.status === 'succeeded'
                                ? 'bg-[#E6F4EE] text-[#006D4B]'
                                : j.status === 'failed'
                                  ? 'bg-[#FFF4F1] text-[#9E422C]'
                                  : 'bg-[#EDEEEA] text-[#1C1B18]'
                            }`}
                          >
                            {j.status}
                          </span>
                        </td>
                        <td className="py-2.5 pr-4 font-mono">
                          {j.progress_pct}% · {j.progress_message}
                        </td>
                        <td className="py-2.5 font-mono text-[#5C605C]">
                          {new Date(j.created_at).toLocaleString()}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          <div className="bg-white border border-[#E6E4DD] rounded-2xl p-6 space-y-4">
            <div className="flex items-center gap-2">
              <ShieldAlert className="w-4 h-4 text-[#1C1B18]" />
              <h2 className="font-headline text-base font-semibold text-[#1C1B18]">
                Project Audit Log
              </h2>
            </div>
            {logs.length === 0 ? (
              <p className="text-xs text-[#5C605C]">No audit events yet.</p>
            ) : (
              <div className="space-y-2">
                {logs.slice(0, 15).map((log) => (
                  <div
                    key={log.id}
                    className="flex flex-wrap items-center justify-between gap-2 px-3.5 py-2.5 rounded-xl bg-[#FAF9F6] border border-[#F4F4F0] text-xs"
                  >
                    <div className="flex items-center gap-2.5">
                      <span className="font-mono font-semibold text-[#1C1B18]">{log.action}</span>
                      <span className="text-[#5C605C]">
                        {log.resource_type} {log.resource_id ? `(${log.resource_id.slice(0, 8)}…)` : ''}
                      </span>
                    </div>
                    <span className="font-mono text-[11px] text-[#5C605C]">
                      {new Date(log.created_at).toLocaleString()}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
};
