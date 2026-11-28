import React, { useState } from 'react';
import { Check, ChevronDown, LogOut, Menu, Plus } from 'lucide-react';
import type { Project, User } from '../types/api';

interface TopBarProps {
  projects: Project[];
  activeProject: Project | null;
  onSelectProject: (project: Project) => void;
  onNewProject: () => void;
  user: User;
  onLogout: () => void;
  onOpenMobileMenu?: () => void;
}

export const TopBar: React.FC<TopBarProps> = ({
  projects,
  activeProject,
  onSelectProject,
  onNewProject,
  user,
  onLogout,
  onOpenMobileMenu,
}) => {
  const [dropdownOpen, setDropdownOpen] = useState(false);

  return (
    <header className="fixed top-0 left-0 lg:left-60 right-0 h-16 bg-white/90 backdrop-blur-xl border-b border-[#E6E4DD] z-30">
      <div
        className="absolute inset-0 pointer-events-none opacity-55"
        style={{
          background:
            'radial-gradient(ellipse at 35% -10%, #FEF3C7 0%, #E0F2FE 45%, transparent 80%)',
        }}
      />
      <div className="relative h-full px-3 sm:px-6 flex items-center justify-between gap-2 sm:gap-4">
        {/* Mobile Menu Toggle + Active Project Switcher */}
        <div className="flex items-center gap-2 min-w-0">
          {onOpenMobileMenu && (
            <button
              type="button"
              onClick={onOpenMobileMenu}
              aria-label="Open menu"
              className="lg:hidden p-2 rounded-lg border border-[#E6E4DD] bg-white/90 text-[#1C1B18] hover:bg-[#F4F4F0] shrink-0"
            >
              <Menu className="w-4 h-4" />
            </button>
          )}
          <div className="relative min-w-0">
            <button
              type="button"
              onClick={() => setDropdownOpen((v) => !v)}
              className="flex items-center gap-2 px-2.5 sm:px-3 py-1.5 rounded-lg bg-white/80 border border-[#E6E4DD] hover:bg-[#F4F4F0] transition-colors text-left max-w-[165px] sm:max-w-[260px]"
            >
              <div className="flex flex-col min-w-0">
                <span className="text-xs font-semibold text-[#1C1B18] leading-tight truncate">
                  {activeProject ? activeProject.name : 'No Project Selected'}
                </span>
                <span className="text-[10px] text-[#5C605C] leading-tight truncate">
                  {activeProject
                    ? activeProject.industry || activeProject.niche || 'Active Workspace'
                    : 'Create a project'}
                </span>
              </div>
              <ChevronDown className="w-3.5 h-3.5 text-[#5C605C] shrink-0" />
            </button>

            {dropdownOpen && (
              <div className="absolute left-0 mt-1.5 w-[min(18rem,calc(100vw-2rem))] bg-white border border-[#E6E4DD] rounded-xl shadow-lg py-1.5 z-50">
              <p className="px-3 py-1 text-[10px] font-mono uppercase tracking-wider text-[#5C605C]">
                Switch Project Workspace
              </p>
              {projects.length === 0 ? (
                <p className="px-3 py-2 text-xs text-[#5C605C]">No projects yet.</p>
              ) : (
                <div className="max-h-64 overflow-y-auto">
                  {projects.map((proj) => (
                    <button
                      key={proj.id}
                      type="button"
                      onClick={() => {
                        onSelectProject(proj);
                        setDropdownOpen(false);
                      }}
                      className="w-full px-3 py-2 flex items-center justify-between text-left hover:bg-[#F4F4F0] transition-colors"
                    >
                      <div className="min-w-0 pr-2">
                        <p className="text-xs font-medium text-[#1C1B18] truncate">{proj.name}</p>
                        <p className="text-[10px] text-[#5C605C] truncate">
                          {proj.status === 'archived' ? 'Archived' : proj.industry || 'Active'}
                        </p>
                      </div>
                      {activeProject?.id === proj.id && (
                        <Check className="w-3.5 h-3.5 text-[#006D4B] shrink-0" />
                      )}
                    </button>
                  ))}
                </div>
              )}
              </div>
            )}
          </div>
        </div>

        {/* Right Controls */}
        <div className="flex items-center gap-2 sm:gap-3 shrink-0">
          <div className="hidden lg:flex items-center gap-2 px-2.5 py-1 rounded-full bg-[#EDEEEA] text-[11px] font-medium text-[#1C1B18]">
            <span className="w-1.5 h-1.5 rounded-full bg-[#006D4B]" />
            <span>Project Isolation Enforced</span>
          </div>

          <button
            type="button"
            onClick={onNewProject}
            className="inline-flex items-center gap-1.5 px-2.5 sm:px-3.5 py-1.5 rounded-full text-xs font-medium bg-[#1C1B18] text-[#FAF9F6] hover:opacity-90 transition-opacity whitespace-nowrap shrink-0"
          >
            <Plus className="w-3.5 h-3.5 shrink-0" />
            <span className="hidden sm:inline">New Project</span>
            <span className="sm:hidden">New</span>
          </button>

          <div className="flex items-center gap-1.5 sm:gap-2.5 pl-1.5 sm:pl-2 border-l border-[#E6E4DD] shrink-0">
            <div className="w-8 h-8 rounded-full bg-[#EDEEEA] text-[#1C1B18] flex items-center justify-center font-headline font-semibold text-xs">
              {user.full_name
                .split(' ')
                .map((p) => p[0])
                .join('')
                .slice(0, 2)
                .toUpperCase()}
            </div>
            <div className="hidden md:flex flex-col text-left">
              <span className="text-xs font-medium text-[#1C1B18] leading-tight">
                {user.full_name}
              </span>
              <span className="text-[10px] font-mono text-[#5C605C] leading-tight uppercase">
                {user.role}
              </span>
            </div>
            <button
              type="button"
              title="Sign out"
              onClick={onLogout}
              className="p-1.5 rounded-lg text-[#5C605C] hover:text-[#1C1B18] hover:bg-[#F4F4F0] transition-colors"
            >
              <LogOut className="w-4 h-4" />
            </button>
          </div>
        </div>
      </div>
    </header>
  );
};
