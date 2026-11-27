import React, { useState } from 'react';
import {
  Archive,
  Copy,
  Edit3,
  ExternalLink,
  FolderPlus,
  RotateCcw,
  Search,
  Trash2,
} from 'lucide-react';
import type { Project } from '../types/api';

interface ProjectsViewProps {
  projects: Project[];
  activeProject: Project | null;
  onSelectProject: (project: Project) => void;
  onNewProject: () => void;
  onEditProject: (project: Project) => void;
  onDuplicateProject: (project: Project) => Promise<void>;
  onArchiveToggle: (project: Project) => Promise<void>;
  onDeleteProject: (project: Project) => Promise<void>;
}

export const ProjectsView: React.FC<ProjectsViewProps> = ({
  projects,
  activeProject,
  onSelectProject,
  onNewProject,
  onEditProject,
  onDuplicateProject,
  onArchiveToggle,
  onDeleteProject,
}) => {
  const [filter, setFilter] = useState<'all' | 'active' | 'archived'>('all');
  const [search, setSearch] = useState('');
  const [busyId, setBusyId] = useState<string | null>(null);

  const filtered = projects.filter((p) => {
    if (filter !== 'all' && p.status !== filter) return false;
    if (!search.trim()) return true;
    const q = search.toLowerCase();
    return (
      p.name.toLowerCase().includes(q) ||
      p.industry.toLowerCase().includes(q) ||
      p.niche.toLowerCase().includes(q) ||
      p.business_description.toLowerCase().includes(q)
    );
  });

  const activeCount = projects.filter((p) => p.status === 'active').length;
  const archivedCount = projects.filter((p) => p.status === 'archived').length;

  const runAction = async (id: string, fn: () => Promise<void>) => {
    setBusyId(id);
    try {
      await fn();
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
        <div>
          <h1 className="font-headline text-2xl font-semibold text-[#1C1B18] tracking-tight">
            Projects &amp; Isolated Workspaces
          </h1>
          <p className="text-xs text-[#5C605C] mt-1">
            Create, edit, duplicate, archive, or delete independent product pipelines with logical data isolation.
          </p>
        </div>
        <button
          type="button"
          onClick={onNewProject}
          className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full text-xs font-medium bg-[#1C1B18] text-[#FAF9F6] hover:opacity-90 shrink-0"
        >
          <FolderPlus className="w-3.5 h-3.5" />
          <span>New Project</span>
        </button>
      </div>

      {/* Filter & Search Bar */}
      <div className="bg-white border border-[#E6E4DD] rounded-2xl p-3 flex flex-col md:flex-row md:items-center justify-between gap-3">
        <div className="flex items-center gap-1.5">
          {[
            { id: 'all' as const, label: `All (${projects.length})` },
            { id: 'active' as const, label: `Active (${activeCount})` },
            { id: 'archived' as const, label: `Archived (${archivedCount})` },
          ].map((tab) => (
            <button
              key={tab.id}
              type="button"
              onClick={() => setFilter(tab.id)}
              className={`px-3 py-1 rounded-full text-xs font-medium transition-colors ${
                filter === tab.id
                  ? 'bg-[#1C1B18] text-white'
                  : 'text-[#5C605C] hover:bg-[#F4F4F0] hover:text-[#1C1B18]'
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>

        <div className="relative w-full md:w-72">
          <Search className="w-3.5 h-3.5 text-[#5C605C] absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Filter by name, industry, niche..."
            className="w-full h-8 pl-8 pr-3 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs focus:outline-none focus:border-[#1C1B18]"
          />
        </div>
      </div>

      {/* Project List */}
      {filtered.length === 0 ? (
        <div className="bg-white border border-dashed border-[#E6E4DD] rounded-2xl p-10 text-center">
          <p className="font-headline text-sm font-semibold text-[#1C1B18] mb-1">
            No matching projects
          </p>
          <p className="text-xs text-[#5C605C] mb-4">
            {projects.length === 0
              ? 'Create your first project workspace to store your website URL, product offer, and targeting preferences.'
              : 'Adjust your search query or status filter.'}
          </p>
          {projects.length === 0 && (
            <button
              type="button"
              onClick={onNewProject}
              className="px-4 py-2 rounded-full text-xs font-medium bg-[#1C1B18] text-white"
            >
              Create Project
            </button>
          )}
        </div>
      ) : (
        <div className="space-y-3">
          {filtered.map((project) => {
            const isActive = activeProject?.id === project.id;
            const busy = busyId === project.id;
            return (
              <div
                key={project.id}
                className={`bg-white rounded-2xl p-5 border transition-all ${
                  isActive ? 'border-[#1C1B18] shadow-sm' : 'border-[#E6E4DD]'
                }`}
              >
                <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4 mb-4">
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2 mb-1">
                      <h3 className="font-headline text-base font-semibold text-[#1C1B18]">
                        {project.name}
                      </h3>
                      <span
                        className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-medium ${
                          project.status === 'active'
                            ? 'bg-[#E6F4EE] text-[#006D4B]'
                            : 'bg-[#EDEEEA] text-[#5C605C]'
                        }`}
                      >
                        <span
                          className={`w-1.5 h-1.5 rounded-full ${
                            project.status === 'active' ? 'bg-[#006D4B]' : 'bg-[#5C605C]'
                          }`}
                        />
                        {project.status}
                      </span>
                      {isActive && (
                        <span className="px-2 py-0.5 rounded-full text-[10px] font-mono bg-[#1C1B18] text-white">
                          ACTIVE WORKSPACE
                        </span>
                      )}
                    </div>
                    <p className="text-xs text-[#5C605C] line-clamp-2">
                      {project.business_description || 'No business description added yet.'}
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center gap-2 shrink-0">
                    <button
                      type="button"
                      onClick={() => onSelectProject(project)}
                      className={`px-3.5 py-1.5 rounded-full text-xs font-medium ${
                        isActive
                          ? 'bg-[#1C1B18] text-white'
                          : 'bg-[#EDEEEA] text-[#1C1B18] hover:bg-[#E6E4DD]'
                      }`}
                    >
                      {isActive ? 'Selected' : 'Switch Workspace'}
                    </button>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => onEditProject(project)}
                      title="Edit project"
                      className="p-2 rounded-lg border border-[#E6E4DD] text-[#5C605C] hover:text-[#1C1B18] hover:bg-[#F4F4F0]"
                    >
                      <Edit3 className="w-3.5 h-3.5" />
                    </button>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => runAction(project.id, () => onDuplicateProject(project))}
                      title="Duplicate project"
                      className="p-2 rounded-lg border border-[#E6E4DD] text-[#5C605C] hover:text-[#1C1B18] hover:bg-[#F4F4F0]"
                    >
                      <Copy className="w-3.5 h-3.5" />
                    </button>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => runAction(project.id, () => onArchiveToggle(project))}
                      title={project.status === 'active' ? 'Archive project' : 'Restore project'}
                      className="p-2 rounded-lg border border-[#E6E4DD] text-[#5C605C] hover:text-[#1C1B18] hover:bg-[#F4F4F0]"
                    >
                      {project.status === 'active' ? (
                        <Archive className="w-3.5 h-3.5" />
                      ) : (
                        <RotateCcw className="w-3.5 h-3.5" />
                      )}
                    </button>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => {
                        if (window.confirm(`Permanently delete "${project.name}" and its isolated data?`)) {
                          void runAction(project.id, () => onDeleteProject(project));
                        }
                      }}
                      title="Delete project"
                      className="p-2 rounded-lg border border-[#E6E4DD] text-[#9E422C] hover:bg-[#FFF4F1]"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>

                <div className="bg-[#FAF9F6] border border-[#F4F4F0] rounded-xl p-3.5 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
                  <div>
                    <p className="text-[10px] font-mono uppercase text-[#5C605C]">Website</p>
                    {project.website_url ? (
                      <a
                        href={project.website_url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 font-medium text-[#0053DC] hover:underline mt-0.5 truncate max-w-full"
                      >
                        <span className="truncate">{project.website_url}</span>
                        <ExternalLink className="w-3 h-3 shrink-0" />
                      </a>
                    ) : (
                      <p className="text-[#5C605C] mt-0.5">Manual description mode</p>
                    )}
                  </div>

                  <div>
                    <p className="text-[10px] font-mono uppercase text-[#5C605C]">Industry &amp; Niche</p>
                    <p className="font-medium text-[#1C1B18] mt-0.5 truncate">
                      {[project.industry, project.niche].filter(Boolean).join(' · ') || 'Unspecified'}
                    </p>
                  </div>

                  <div>
                    <p className="text-[10px] font-mono uppercase text-[#5C605C]">Geography</p>
                    <p className="font-medium text-[#1C1B18] mt-0.5 truncate">
                      {project.geo_targets.length > 0 ? project.geo_targets.join(', ') : 'Global / Any'}
                    </p>
                  </div>

                  <div>
                    <p className="text-[10px] font-mono uppercase text-[#5C605C]">Target Sizes</p>
                    <p className="font-mono text-[#1C1B18] mt-0.5 truncate">
                      {project.target_company_sizes.length > 0
                        ? project.target_company_sizes.join(', ')
                        : 'Any'}
                    </p>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};
