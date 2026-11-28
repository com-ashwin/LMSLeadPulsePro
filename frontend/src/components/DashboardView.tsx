import React from 'react';
import { ArrowRight, Cpu, FolderPlus, Layers, ShieldCheck, Sparkles } from 'lucide-react';
import type { NavSection, Project, ProjectSummaryAnalytics, User } from '../types/api';
import { PipelineStepper } from './PipelineStepper';

interface DashboardViewProps {
  user: User;
  projects: Project[];
  activeProject: Project | null;
  analytics: ProjectSummaryAnalytics | null;
  onNavigate: (section: NavSection) => void;
  onNewProject: () => void;
  onSelectProject: (project: Project) => void;
}

export const DashboardView: React.FC<DashboardViewProps> = ({
  user,
  projects,
  activeProject,
  analytics,
  onNavigate,
  onNewProject,
  onSelectProject,
}) => {
  const cards = [
    {
      label: 'Total Projects',
      value: analytics?.total_projects ?? projects.length,
      unit: 'workspaces',
      note: `${analytics?.active_projects ?? 0} active · ${analytics?.archived_projects ?? 0} archived`,
    },
    {
      label: 'Configured Integrations',
      value: analytics?.configured_integrations ?? 0,
      unit: 'providers',
      note: 'AES-256-GCM encrypted per project',
    },
    {
      label: 'Leads Discovered',
      value: analytics?.leads_discovered ?? 0,
      unit: 'records',
      note: 'Real leads only (Phase 3 discovery)',
    },
    {
      label: 'Active Campaigns',
      value: analytics?.active_campaigns ?? 0,
      unit: 'sequences',
      note: 'Approval-gated outreach (Phase 5)',
    },
  ];

  return (
    <div className="space-y-8">
      {/* Editorial Header */}
      <div className="flex flex-col lg:flex-row lg:items-end justify-between gap-4">
        <div className="space-y-1.5 max-w-2xl">
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-medium bg-[#EDEEEA] text-[#1C1B18] whitespace-nowrap">
              <span className="w-1.5 h-1.5 rounded-full bg-[#006D4B]" />
              V1.0 Full Pipeline Active
            </span>
            <span className="text-xs font-mono text-[#5C605C]">
              Multi-Project Isolation &amp; Cloud LLM Hub
            </span>
          </div>
          <h1 className="font-headline text-2xl md:text-3xl font-semibold text-[#1C1B18] tracking-tight">
            Welcome, {user.full_name.split(' ')[0]}.
            {activeProject
              ? ` Active workspace: ${activeProject.name}.`
              : ' Create your first project workspace.'}
          </h1>
          <p className="text-xs md:text-sm text-[#5C605C]">
            All counts below reflect real database state. No sample leads or simulated metrics are displayed.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5 shrink-0">
          <button
            type="button"
            onClick={() => onNavigate('integrations')}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full text-xs font-medium bg-white border border-[#E6E4DD] text-[#1C1B18] hover:bg-[#F4F4F0] transition-colors"
          >
            <Cpu className="w-3.5 h-3.5 text-[#0053DC]" />
            <span>Configure Online LLM</span>
          </button>
          <button
            type="button"
            onClick={onNewProject}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full text-xs font-medium bg-[#1C1B18] text-[#FAF9F6] hover:opacity-90 transition-opacity"
          >
            <FolderPlus className="w-3.5 h-3.5" />
            <span>New Project</span>
          </button>
        </div>
      </div>

      {/* 9-Step Workflow Stepper */}
      <PipelineStepper
        stageStatus={analytics?.pipeline_stage_status}
        onNavigate={onNavigate}
      />

      {/* 4 Tabular Metric Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {cards.map((card) => (
          <div
            key={card.label}
            className="bg-white border border-[#E6E4DD] rounded-2xl p-5 flex flex-col justify-between shadow-[0_1px_4px_rgba(28,27,24,0.02)]"
          >
            <div className="flex items-center justify-between gap-2 mb-3">
              <span className="text-xs font-medium text-[#5C605C]">{card.label}</span>
              <span className="px-2 py-0.5 rounded-full text-[10px] font-mono bg-[#F4F4F0] text-[#5C605C] whitespace-nowrap shrink-0">
                LIVE DB
              </span>
            </div>
            <div>
              <div className="flex items-baseline gap-2 mb-1">
                <span className="text-3xl font-semibold font-mono tabular-nums tracking-tight text-[#1C1B18]">
                  {card.value}
                </span>
                <span className="text-xs font-mono text-[#5C605C]">{card.unit}</span>
              </div>
              <p className="text-xs text-[#5C605C]">{card.note}</p>
            </div>
          </div>
        ))}
      </div>

      {/* Two-Column Actionable Area */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-6 items-start">
        {/* Projects Directory Preview */}
        <div className="xl:col-span-8 bg-white border border-[#E6E4DD] rounded-2xl p-6 space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="font-headline text-base font-semibold text-[#1C1B18]">
                Your Project Workspaces
              </h2>
              <p className="text-xs text-[#5C605C]">
                Select a workspace to isolate business context, AI providers, and future leads.
              </p>
            </div>
            <button
              type="button"
              onClick={() => onNavigate('projects')}
              className="text-xs font-medium text-[#1C1B18] inline-flex items-center gap-1 hover:text-[#0053DC]"
            >
              <span>Manage All</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>

          {projects.length === 0 ? (
            <div className="border border-dashed border-[#E6E4DD] rounded-xl p-8 text-center bg-[#FAF9F6]">
              <Layers className="w-7 h-7 text-[#5C605C] mx-auto mb-2.5" />
              <h3 className="font-headline text-sm font-semibold text-[#1C1B18] mb-1">
                No project workspaces yet
              </h3>
              <p className="text-xs text-[#5C605C] max-w-md mx-auto mb-4">
                Start by creating a project with your business website URL or plain-English product
                description, target geography, and target industries.
              </p>
              <button
                type="button"
                onClick={onNewProject}
                className="px-4 py-2 rounded-full text-xs font-medium bg-[#1C1B18] text-white hover:opacity-90"
              >
                Create Your First Project
              </button>
            </div>
          ) : (
            <div className="space-y-2.5">
              {projects.slice(0, 5).map((p) => {
                const isSelected = activeProject?.id === p.id;
                return (
                  <div
                    key={p.id}
                    className={`rounded-xl p-4 border transition-colors flex flex-col sm:flex-row sm:items-center justify-between gap-3 ${
                      isSelected
                        ? 'bg-[#FAF9F6] border-[#1C1B18]'
                        : 'bg-white border-[#E6E4DD] hover:bg-[#FAF9F6]'
                    }`}
                  >
                    <div className="min-w-0">
                      <div className="flex items-center gap-2 mb-0.5">
                        <span className="font-headline text-sm font-semibold text-[#1C1B18] truncate">
                          {p.name}
                        </span>
                        <span
                          className={`px-2 py-0.5 rounded-full text-[10px] font-medium ${
                            p.status === 'active'
                              ? 'bg-[#E6F4EE] text-[#006D4B]'
                              : 'bg-[#EDEEEA] text-[#5C605C]'
                          }`}
                        >
                          {p.status}
                        </span>
                      </div>
                      <p className="text-xs text-[#5C605C] truncate">
                        {p.business_description || p.website_url || 'No description added yet'}
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={() => onSelectProject(p)}
                      className={`px-3 py-1.5 rounded-full text-xs font-medium shrink-0 ${
                        isSelected
                          ? 'bg-[#1C1B18] text-white'
                          : 'bg-[#EDEEEA] text-[#1C1B18] hover:bg-[#E6E4DD]'
                      }`}
                    >
                      {isSelected ? 'Active Workspace' : 'Open Workspace'}
                    </button>
                  </div>
                );
              })}
            </div>
          )}
        </div>

        {/* Phase 1 Readiness Checklist */}
        <div className="xl:col-span-4 bg-white border border-[#E6E4DD] rounded-2xl p-6 space-y-4">
          <div className="flex items-center gap-2">
            <Sparkles className="w-4 h-4 text-[#006D4B]" />
            <h2 className="font-headline text-base font-semibold text-[#1C1B18]">
              Next Setup Steps
            </h2>
          </div>

          <div className="space-y-3 text-xs">
            <div className="p-3.5 rounded-xl bg-[#FAF9F6] border border-[#E6E4DD]">
              <p className="font-semibold text-[#1C1B18] mb-1">1. Define Business Context</p>
              <p className="text-[#5C605C] mb-2">
                Add your website URL, product details, and target industries inside Projects.
              </p>
              <button
                type="button"
                onClick={() => onNavigate('projects')}
                className="font-medium text-[#0053DC] hover:underline"
              >
                Open Projects →
              </button>
            </div>

            <div className="p-3.5 rounded-xl bg-[#FAF9F6] border border-[#E6E4DD]">
              <p className="font-semibold text-[#1C1B18] mb-1">2. Connect an Online LLM</p>
              <p className="text-[#5C605C] mb-2">
                No local CPU/GPU needed — connect Google Gemini, Groq, OpenRouter, OpenAI, or Claude.
              </p>
              <button
                type="button"
                onClick={() => onNavigate('integrations')}
                className="font-medium text-[#0053DC] hover:underline"
              >
                Configure Cloud AI Key →
              </button>
            </div>

            <div className="p-3.5 rounded-xl bg-[#FAF9F6] border border-[#E6E4DD] flex items-start gap-2.5">
              <ShieldCheck className="w-4 h-4 text-[#006D4B] shrink-0 mt-0.5" />
              <p className="text-[#5C605C] leading-relaxed">
                Phases 1–6 active: Website Intel, Lead Discovery, Opportunities, 8x7 Pitch Studio, CRM, Approved Outreach Campaigns, and India DPDP Analytics.
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
