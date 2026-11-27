import React, { useEffect, useState } from 'react';
import { Activity, Play, RefreshCw, ShieldAlert } from 'lucide-react';
import { api } from '../api/client';
import type { AuditLog, BackgroundJob, HealthStatus, Project, User } from '../types/api';

interface SettingsViewProps {
  user: User;
  activeProject: Project | null;
  health: HealthStatus | null;
}

export const SettingsView: React.FC<SettingsViewProps> = ({ user, activeProject, health }) => {
  const [jobs, setJobs] = useState<BackgroundJob[]>([]);
  const [logs, setLogs] = useState<AuditLog[]>([]);
  const [busy, setBusy] = useState(false);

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

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-headline text-2xl font-semibold text-[#1C1B18] tracking-tight">
          Settings, Worker Diagnostics &amp; Audit Trail
        </h1>
        <p className="text-xs text-[#5C605C] mt-1">
          Verify isolated environment health, test the DB-backed job queue (no Redis/Docker), and inspect project audit events.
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
            Isolated Runtime Status
          </p>
          <p className="text-sm font-semibold text-[#1C1B18]">
            Database: {health?.database.dialect ?? 'connecting'} (
            {health?.database.connected ? 'connected' : 'offline'})
          </p>
          <p className="text-[#5C605C]">
            Queue Mode: <span className="font-mono">{health?.worker.mode ?? 'db_backed'}</span>
          </p>
          <p className="text-[#006D4B] font-medium">
            Docker Required: No · Redis Required: No
          </p>
        </div>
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
