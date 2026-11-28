import React from 'react';
import { Check } from 'lucide-react';
import type { NavSection } from '../types/api';

interface PipelineStepperProps {
  stageStatus?: Record<string, string>;
  onNavigate: (section: NavSection) => void;
}

const STEPS: {
  key: string;
  title: string;
  subtitle: string;
  target: NavSection;
}[] = [
  { key: 'business_description', title: '1. Business', subtitle: 'Project profile', target: 'projects' },
  { key: 'website_intelligence', title: '2. Website Intel', subtitle: 'Crawl & analyze', target: 'website-intelligence' },
  { key: 'ideal_customer_profile', title: '3. ICP Profile', subtitle: 'Target audience', target: 'website-intelligence' },
  { key: 'lead_discovery', title: '4. Discovery', subtitle: 'OSM, Places & CSV', target: 'lead-discovery' },
  { key: 'lead_enrichment', title: '5. Enrichment', subtitle: 'Verify & score leads', target: 'lead-database' },
  { key: 'opportunity_analysis', title: '6. Opportunities', subtitle: 'Site & UX signals', target: 'opportunity-intelligence' },
  { key: 'pitch_studio', title: '7. Pitch Studio', subtitle: '8 tones × 7 formats', target: 'pitch-studio' },
  { key: 'outreach_campaigns', title: '8. Outreach', subtitle: 'Phase 5 sequences', target: 'campaigns' },
  { key: 'conversion_tracking', title: '9. Conversion', subtitle: 'Phase 5 CRM', target: 'analytics' },
];

export const PipelineStepper: React.FC<PipelineStepperProps> = ({ stageStatus = {}, onNavigate }) => {
  const completedCount = STEPS.filter((s) => stageStatus[s.key] === 'completed').length;
  const pct = Math.round((completedCount / STEPS.length) * 100);

  return (
    <div className="bg-white border border-[#E6E4DD] rounded-2xl p-5 md:p-6 shadow-[0_1px_6px_rgba(28,27,24,0.03)]">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-5 mb-5 bg-[#FAF9F6] border border-[#F4F4F0] rounded-xl p-3.5">
        <div>
          <p className="text-xs font-semibold text-[#1C1B18] font-headline">
            Platform Intelligence Workflow
          </p>
          <p className="text-[11px] text-[#5C605C]">
            Business Description → Website Intelligence → ICP → Discovery → Enrichment → Opportunity → Pitch → Outreach → Conversion
          </p>
        </div>
        <div className="flex items-center gap-3 shrink-0">
          <span className="text-xs font-mono font-semibold text-[#1C1B18]">{pct}%</span>
          <div className="w-24 h-1.5 bg-[#E6E4DD] rounded-full overflow-hidden">
            <div
              className="h-full bg-[#1C1B18] rounded-full transition-all duration-300"
              style={{ width: `${pct}%` }}
            />
          </div>
        </div>
      </div>

      <div className="overflow-x-auto pb-1">
        <div className="min-w-[880px] grid grid-cols-9 gap-2">
          {STEPS.map((step, index) => {
            const st = stageStatus[step.key] ?? 'pending';
            const done = st === 'completed';
            return (
              <button
                key={step.key}
                type="button"
                onClick={() => onNavigate(step.target)}
                className={`group flex flex-col items-start text-left transition-opacity ${
                  done ? 'opacity-100' : 'opacity-75 hover:opacity-100'
                }`}
              >
                <div className="flex items-center w-full mb-2">
                  <span
                    className={`w-6 h-6 rounded-full flex items-center justify-center text-[11px] font-mono z-10 border ${
                      done
                        ? 'bg-[#E6F4EE] border-[#A7DFC8] text-[#006D4B]'
                        : 'bg-[#F4F4F0] border-[#E6E4DD] text-[#5C605C]'
                    }`}
                  >
                    {done ? <Check className="w-3.5 h-3.5" /> : index + 1}
                  </span>
                  {index < STEPS.length - 1 && (
                    <div className="h-[2px] flex-1 bg-[#E6E4DD] -ml-0.5" />
                  )}
                </div>
                <span className="text-[11px] font-medium text-[#1C1B18] truncate w-full group-hover:text-[#0053DC]">
                  {step.title}
                </span>
                <span className="text-[10px] text-[#5C605C] truncate w-full">
                  {done ? 'Ready' : step.subtitle}
                </span>
              </button>
            );
          })}
        </div>
      </div>
    </div>
  );
};
