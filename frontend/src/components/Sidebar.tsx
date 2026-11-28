import React from 'react';
import {
  BarChart3,
  Cpu,
  Database,
  FolderKanban,
  Globe,
  LayoutGrid,
  Lightbulb,
  Radar,
  Send,
  Settings,
  Sparkles,
  X,
} from 'lucide-react';
import type { HealthStatus, NavSection } from '../types/api';

interface SidebarProps {
  activeSection: NavSection;
  onSelect: (section: NavSection) => void;
  health: HealthStatus | null;
  mobileOpen?: boolean;
  onCloseMobile?: () => void;
}

const NAV_ITEMS: { id: NavSection; label: string; icon: React.ComponentType<{ className?: string }>; phase?: string }[] = [
  { id: 'dashboard', label: 'Dashboard', icon: LayoutGrid },
  { id: 'projects', label: 'Projects', icon: FolderKanban },
  { id: 'website-intelligence', label: 'Website Intel & ICP', icon: Globe },
  { id: 'lead-discovery', label: 'Lead Discovery', icon: Radar },
  { id: 'opportunity-intelligence', label: 'Opportunity Intelligence', icon: Lightbulb },
  { id: 'lead-database', label: 'Lead Database', icon: Database },
  { id: 'pitch-studio', label: 'Pitch Studio', icon: Sparkles },
  { id: 'campaigns', label: 'Campaigns', icon: Send },
  { id: 'analytics', label: 'Analytics', icon: BarChart3 },
  { id: 'integrations', label: 'Integrations', icon: Cpu },
  { id: 'settings', label: 'Settings', icon: Settings },
];

export const Sidebar: React.FC<SidebarProps> = ({
  activeSection,
  onSelect,
  health,
  mobileOpen = false,
  onCloseMobile,
}) => {
  return (
    <>
      {mobileOpen && (
        <div
          className="fixed inset-0 bg-black/35 backdrop-blur-[1px] z-40 lg:hidden"
          onClick={onCloseMobile}
          aria-hidden="true"
        />
      )}
      <aside
        className={`fixed left-0 top-0 bottom-0 w-72 lg:w-60 bg-white border-r border-[#E6E4DD] z-50 lg:z-40 flex flex-col justify-between transition-transform duration-200 ease-out ${
          mobileOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'
        }`}
      >
        <div className="flex flex-col min-h-0 flex-1">
          <div className="h-16 px-4 flex items-center justify-between border-b border-[#F4F4F0] shrink-0">
            <div className="flex items-center gap-2.5 min-w-0">
              <div className="w-7 h-7 rounded-lg bg-[#1C1B18] text-[#FAF9F6] flex items-center justify-center font-headline font-bold text-xs shrink-0">
                LP
              </div>
              <span className="font-headline font-semibold text-base tracking-tight text-[#1C1B18] truncate">
                LeadPulse
              </span>
              <span className="px-1.5 py-0.5 rounded text-[10px] font-mono font-medium bg-[#ECFDF5] text-[#065F46] whitespace-nowrap shrink-0">
                V1.0 READY
              </span>
            </div>
            {onCloseMobile && (
              <button
                type="button"
                onClick={onCloseMobile}
                aria-label="Close menu"
                className="lg:hidden p-1.5 rounded-lg text-[#5C605C] hover:text-[#1C1B18] hover:bg-[#F4F4F0]"
              >
                <X className="w-4 h-4" />
              </button>
            )}
          </div>

          <div className="px-3 py-4 overflow-y-auto flex-1">
            <p className="px-2.5 pb-2 text-[10px] font-mono uppercase tracking-wider text-[#5C605C]/80">
              Platform
            </p>
            <nav className="space-y-0.5">
              {NAV_ITEMS.map((item) => {
                const Icon = item.icon;
                const isActive = activeSection === item.id;
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => {
                      onSelect(item.id);
                      onCloseMobile?.();
                    }}
                    className={`w-full flex items-center justify-between px-2.5 py-2 rounded-lg text-xs transition-colors ${
                      isActive
                        ? 'bg-[#EDEEEA] text-[#1C1B18] font-semibold'
                        : 'text-[#5C605C] hover:bg-[#F4F4F0] hover:text-[#1C1B18]'
                    }`}
                  >
                    <span className="flex items-center gap-2.5 truncate">
                      <Icon className="w-4 h-4 shrink-0" />
                      <span className="truncate">{item.label}</span>
                    </span>
                    {item.phase && (
                      <span className="px-1.5 py-0.5 rounded text-[9px] font-mono bg-[#FAF9F6] border border-[#E6E4DD] text-[#5C605C]">
                        {item.phase}
                      </span>
                    )}
                  </button>
                );
              })}
            </nav>
          </div>
        </div>

        <div className="p-3 border-t border-[#F4F4F0] shrink-0">
          <div className="bg-[#FAF9F6] border border-[#E6E4DD] rounded-xl p-3 space-y-1.5">
            <div className="flex items-center justify-between text-[11px]">
              <span className="font-medium text-[#1C1B18]">Runtime Isolation</span>
              <span className="inline-flex items-center gap-1 font-mono text-[10px] text-[#006D4B]">
                <span className="w-1.5 h-1.5 rounded-full bg-[#006D4B]" />
                {health?.database.connected
                  ? (health.database.provider ?? health.database.dialect).toUpperCase()
                  : 'SYNCING'}
              </span>
            </div>
            <p className="text-[10px] text-[#5C605C] leading-snug">
              Native DB worker active. Zero Docker or Redis dependency.
            </p>
          </div>
        </div>
      </aside>
    </>
  );
};
