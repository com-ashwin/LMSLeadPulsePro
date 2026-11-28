import { useCallback, useEffect, useState } from 'react';
import { api, clearTokens, getStoredTokens, setUnauthorizedHandler } from './api/client';
import { AuthScreen } from './components/AuthScreen';
import { DashboardView } from './components/DashboardView';
import { IntegrationsView } from './components/IntegrationsView';
import { IntelligenceView } from './components/IntelligenceView';
import { ProjectModal } from './components/ProjectModal';
import { ProjectsView } from './components/ProjectsView';
import { SettingsView } from './components/SettingsView';
import { Sidebar } from './components/Sidebar';
import { TopBar } from './components/TopBar';
import { UpcomingPhaseView } from './components/UpcomingPhaseView';
import type {
  HealthStatus,
  NavSection,
  Project,
  ProjectPayload,
  ProjectSummaryAnalytics,
  User,
} from './types/api';

const ACTIVE_PROJECT_KEY = 'leadpulse_active_project_id';

export function App() {
  const [user, setUser] = useState<User | null>(null);
  const [authChecking, setAuthChecking] = useState(true);
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [section, setSection] = useState<NavSection>('dashboard');

  const [projects, setProjects] = useState<Project[]>([]);
  const [activeProject, setActiveProject] = useState<Project | null>(null);
  const [analytics, setAnalytics] = useState<ProjectSummaryAnalytics | null>(null);

  const [modalOpen, setModalOpen] = useState(false);
  const [editingProject, setEditingProject] = useState<Project | null>(null);
  const [sessionNotice, setSessionNotice] = useState<string | null>(null);

  const refreshProjects = useCallback(async (preferredId?: string) => {
    const res = await api.listProjects('all');
    setProjects(res.items);

    const savedId = preferredId ?? localStorage.getItem(ACTIVE_PROJECT_KEY);
    const matched =
      res.items.find((p) => p.id === savedId) ??
      res.items.find((p) => p.status === 'active') ??
      res.items[0] ??
      null;

    setActiveProject(matched);
    if (matched) {
      localStorage.setItem(ACTIVE_PROJECT_KEY, matched.id);
    } else {
      localStorage.removeItem(ACTIVE_PROJECT_KEY);
    }
  }, []);

  const refreshAnalytics = useCallback(async (projectId: string | null) => {
    if (!projectId) {
      setAnalytics(null);
      return;
    }
    const summary = await api.getProjectAnalytics(projectId);
    setAnalytics(summary);
  }, []);

  useEffect(() => {
    setUnauthorizedHandler((reason) => {
      setModalOpen(false);
      setEditingProject(null);
      setUser(null);
      setProjects([]);
      setActiveProject(null);
      setAnalytics(null);
      setSessionNotice(
        `${reason} If running on Vercel without a PostgreSQL DATABASE_URL, ephemeral /tmp storage resets between invocations.`,
      );
    });
    return () => setUnauthorizedHandler(null);
  }, []);

  useEffect(() => {
    void api.health().then(setHealth).catch(() => setHealth(null));
    const { access } = getStoredTokens();
    if (!access) {
      setAuthChecking(false);
      return;
    }
    api
      .me()
      .then(async (me) => {
        setUser(me);
        await refreshProjects();
      })
      .catch(() => {
        clearTokens();
        setUser(null);
      })
      .finally(() => setAuthChecking(false));
  }, [refreshProjects]);

  useEffect(() => {
    if (user && activeProject) {
      void refreshAnalytics(activeProject.id);
    } else {
      setAnalytics(null);
    }
  }, [user, activeProject, refreshAnalytics]);

  const handleAuthenticated = async (loggedUser: User) => {
    setSessionNotice(null);
    setUser(loggedUser);
    await refreshProjects();
  };

  const handleLogout = () => {
    clearTokens();
    setUser(null);
    setProjects([]);
    setActiveProject(null);
    setAnalytics(null);
  };

  const handleSelectProject = (project: Project) => {
    setActiveProject(project);
    localStorage.setItem(ACTIVE_PROJECT_KEY, project.id);
  };

  const handleSaveProject = async (payload: ProjectPayload) => {
    if (editingProject) {
      const updated = await api.updateProject(editingProject.id, payload);
      await refreshProjects(updated.id);
    } else {
      const created = await api.createProject(payload);
      await refreshProjects(created.id);
    }
  };

  const handleDuplicate = async (project: Project) => {
    const dup = await api.duplicateProject(project.id);
    await refreshProjects(dup.id);
  };

  const handleArchiveToggle = async (project: Project) => {
    const updated =
      project.status === 'active'
        ? await api.archiveProject(project.id)
        : await api.restoreProject(project.id);
    await refreshProjects(updated.id);
  };

  const handleDelete = async (project: Project) => {
    await api.deleteProject(project.id);
    await refreshProjects();
  };

  if (authChecking) {
    return (
      <div className="min-h-screen bg-[#FAF9F6] flex items-center justify-center text-xs font-mono text-[#5C605C]">
        Initializing LeadPulse workspace...
      </div>
    );
  }

  if (!user) {
    return <AuthScreen onAuthenticated={handleAuthenticated} sessionNotice={sessionNotice} />;
  }

  return (
    <div className="min-h-screen bg-[#FAF9F6] text-[#1C1B18]">
      <Sidebar activeSection={section} onSelect={setSection} health={health} />
      <TopBar
        projects={projects}
        activeProject={activeProject}
        onSelectProject={handleSelectProject}
        onNewProject={() => {
          setEditingProject(null);
          setModalOpen(true);
        }}
        user={user}
        onLogout={handleLogout}
      />

      <main className="pl-60 pt-16 min-h-screen">
        <div className="max-w-[1480px] mx-auto p-6 md:p-8 lg:p-10">
          {health?.database.persistent === false && (
            <div className="mb-6 px-4 py-3 rounded-xl bg-[#FFFBEB] border border-[#FCD34D] text-xs text-[#92400E]">
              <span className="font-semibold">Ephemeral Serverless Database Active:</span> Vercel is
              currently running on temporary <code className="font-mono">/tmp/leadpulse.db</code>{' '}
              storage, so accounts and workspaces reset between cold starts. Set{' '}
              <code className="font-mono">DATABASE_URL</code> to a cloud PostgreSQL database
              (Supabase or Neon) in Vercel Environment Variables and redeploy.
            </div>
          )}
          {section === 'dashboard' && (
            <DashboardView
              user={user}
              projects={projects}
              activeProject={activeProject}
              analytics={analytics}
              onNavigate={setSection}
              onNewProject={() => {
                setEditingProject(null);
                setModalOpen(true);
              }}
              onSelectProject={handleSelectProject}
            />
          )}

          {section === 'projects' && (
            <ProjectsView
              projects={projects}
              activeProject={activeProject}
              onSelectProject={handleSelectProject}
              onNewProject={() => {
                setEditingProject(null);
                setModalOpen(true);
              }}
              onEditProject={(proj) => {
                setEditingProject(proj);
                setModalOpen(true);
              }}
              onDuplicateProject={handleDuplicate}
              onArchiveToggle={handleArchiveToggle}
              onDeleteProject={handleDelete}
            />
          )}

          {section === 'integrations' && (
            <IntegrationsView
              activeProject={activeProject}
              onUpdated={() => {
                if (activeProject) void refreshAnalytics(activeProject.id);
              }}
            />
          )}

          {section === 'website-intelligence' && (
            <IntelligenceView
              activeProject={activeProject}
              onUpdated={async () => {
                if (activeProject) {
                  await refreshProjects(activeProject.id);
                  await refreshAnalytics(activeProject.id);
                }
              }}
              onNavigate={setSection}
            />
          )}

          {section === 'settings' && (
            <SettingsView user={user} activeProject={activeProject} health={health} />
          )}

          {section === 'lead-discovery' && (
            <UpcomingPhaseView
              title="Lead Discovery Engine"
              phaseLabel="Phase 3"
              description="Discover 20+ real businesses per run from OpenStreetMap, Google Places, Search APIs, Apollo.io, or CSV imports grounded strictly in your approved ICP."
              deliverables={[
                'Pluggable DiscoveryProvider adapters (OSM, Google Places, Search, Apollo)',
                'ICP-driven search planning with pagination & deduplication',
                'Rate limiting, retry backoff, and source URL attribution',
                'Target 20-lead validation runs without invented business fields',
              ]}
              activeProject={activeProject}
              onNavigate={setSection}
            />
          )}

          {section === 'opportunity-intelligence' && (
            <UpcomingPhaseView
              title="Opportunity Intelligence Engine"
              phaseLabel="Phase 4"
              description="Identify evidence-backed reasons why a prospect benefits from your product — separating observed website facts from hypotheses."
              deliverables={[
                'Passive website & UX gap inspection (SSL, mobile, booking, lead capture)',
                'Exact evidence snippets & source URL citations per opportunity',
                'Confidence classification (observed fact vs hypothesis)',
                'Tailored solution mapping and recommended pitching angles',
              ]}
              activeProject={activeProject}
              onNavigate={setSection}
            />
          )}

          {section === 'lead-database' && (
            <UpcomingPhaseView
              title="Lead CRM, Enrichment & Verification"
              phaseLabel="Phases 3 & 5"
              description="Manage discovered companies, 6-state contact verification statuses, 0–100 scoring breakdowns, notes, reminders, Table & Kanban views."
              deliverables={[
                'Public page contact extraction & 6-state email verification tracking',
                'Configurable 0–100 lead scoring weights & rationale',
                '10-stage pipeline across Table and Kanban views',
                'CSV, styled XLSX, PDF, and JSON exports',
              ]}
              activeProject={activeProject}
              onNavigate={setSection}
            />
          )}

          {section === 'pitch-studio' && (
            <UpcomingPhaseView
              title="AI Pitching Studio"
              phaseLabel="Phase 4"
              description="Generate evidence-grounded, personalized outreach stories across 8 tones and 7 formats with automated no-fabrication verification."
              deliverables={[
                '8 tones (Professional, Consultative, Direct, Enterprise, etc.)',
                '7 formats (Cold Email, Follow-up, LinkedIn, WhatsApp, Proposal, Meeting)',
                'Strict fact-checking against observed prospect evidence',
                'Edit, regenerate, approve, copy, and export workflows',
              ]}
              activeProject={activeProject}
              onNavigate={setSection}
            />
          )}

          {section === 'campaigns' && (
            <UpcomingPhaseView
              title="Multi-Channel Outreach Campaigns"
              phaseLabel="Phase 5"
              description="Run manual copy/export outreach or OAuth2 Gmail & Outlook automated campaigns with explicit approval gates and suppression compliance."
              deliverables={[
                'Official Gmail & Microsoft Graph OAuth2 + SMTP connections',
                'Preview-before-send & content-hash-bound approval controls',
                'Daily sending caps, follow-up sequences & bounce/reply tracking',
                'Signed one-click unsubscribe & suppression enforcement',
              ]}
              activeProject={activeProject}
              onNavigate={setSection}
            />
          )}

          {section === 'analytics' && (
            <UpcomingPhaseView
              title="Campaign & Conversion Analytics"
              phaseLabel="Phase 6"
              description="Track verified contacts, delivery rates, replies, meetings, and conversions by project, industry, location, and date range."
              deliverables={[
                'Real-data funnel metrics from discovery to conversion',
                'Filterable by project, industry, location, campaign, and dates',
                'Delivery, bounce, reply, and meeting conversion rates',
                'Project-level & campaign-level PDF/CSV/XLSX reporting',
              ]}
              activeProject={activeProject}
              onNavigate={setSection}
            />
          )}
        </div>
      </main>

      {modalOpen && (
        <ProjectModal
          initial={editingProject}
          onClose={() => {
            setModalOpen(false);
            setEditingProject(null);
          }}
          onSave={handleSaveProject}
        />
      )}
    </div>
  );
}

export default App;
