import React from 'react';
import { ArrowRight, Layers } from 'lucide-react';
import type { NavSection, Project } from '../types/api';

interface UpcomingPhaseViewProps {
  title: string;
  phaseLabel: string;
  description: string;
  deliverables: string[];
  activeProject: Project | null;
  onNavigate: (section: NavSection) => void;
}

export const UpcomingPhaseView: React.FC<UpcomingPhaseViewProps> = ({
  title,
  phaseLabel,
  description,
  deliverables,
  activeProject,
  onNavigate,
}) => {
  return (
    <div className="space-y-6">
      <div>
        <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-[11px] font-mono bg-[#EDEEEA] text-[#1C1B18] mb-2">
          {phaseLabel} Module
        </span>
        <h1 className="font-headline text-2xl font-semibold text-[#1C1B18] tracking-tight">
          {title}
        </h1>
        <p className="text-xs md:text-sm text-[#5C605C] mt-1 max-w-2xl">{description}</p>
      </div>

      <div className="bg-white border border-[#E6E4DD] rounded-2xl p-6 md:p-8 space-y-5">
        <div className="flex items-start gap-3">
          <div className="w-9 h-9 rounded-xl bg-[#F4F4F0] flex items-center justify-center shrink-0">
            <Layers className="w-4 h-4 text-[#1C1B18]" />
          </div>
          <div>
            <h2 className="font-headline text-base font-semibold text-[#1C1B18]">
              {activeProject
                ? `Scoped to Project: ${activeProject.name}`
                : 'No active project selected'}
            </h2>
            <p className="text-xs text-[#5C605C] mt-1">
              In alignment with our zero-mock policy, this module shows no synthetic sample leads or
              fabricated scores. It activates sequentially once Phase 1 validation passes.
            </p>
          </div>
        </div>

        <div className="bg-[#FAF9F6] border border-[#E6E4DD] rounded-xl p-5">
          <p className="text-[11px] font-mono uppercase tracking-wider text-[#5C605C] mb-3">
            Planned Capabilities for This Workspace
          </p>
          <ul className="grid grid-cols-1 md:grid-cols-2 gap-2.5 text-xs text-[#1C1B18]">
            {deliverables.map((item) => (
              <li key={item} className="flex items-start gap-2">
                <span className="w-1.5 h-1.5 rounded-full bg-[#006D4B] mt-1.5 shrink-0" />
                <span>{item}</span>
              </li>
            ))}
          </ul>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <button
            type="button"
            onClick={() => onNavigate('projects')}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full text-xs font-medium bg-[#1C1B18] text-white hover:opacity-90"
          >
            <span>Configure Project Profile</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </button>
          <button
            type="button"
            onClick={() => onNavigate('integrations')}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full text-xs font-medium bg-white border border-[#E6E4DD] text-[#1C1B18] hover:bg-[#F4F4F0]"
          >
            <span>Connect Cloud AI Provider</span>
          </button>
        </div>
      </div>
    </div>
  );
};
