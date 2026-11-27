import React, { useState } from 'react';
import { X } from 'lucide-react';
import type { Project, ProjectPayload } from '../types/api';

interface ProjectModalProps {
  initial?: Project | null;
  onClose: () => void;
  onSave: (payload: ProjectPayload) => Promise<void>;
}

const SIZE_OPTIONS = ['1-10', '11-50', '51-200', '201-500', '501-1000', '1000+'];

export const ProjectModal: React.FC<ProjectModalProps> = ({ initial, onClose, onSave }) => {
  const [name, setName] = useState(initial?.name ?? '');
  const [websiteUrl, setWebsiteUrl] = useState(initial?.website_url ?? '');
  const [industry, setIndustry] = useState(initial?.industry ?? '');
  const [niche, setNiche] = useState(initial?.niche ?? '');
  const [businessDescription, setBusinessDescription] = useState(
    initial?.business_description ?? '',
  );
  const [productDetails, setProductDetails] = useState(initial?.product_details ?? '');
  const [geoInput, setGeoInput] = useState((initial?.geo_targets ?? []).join(', '));
  const [targetIndInput, setTargetIndInput] = useState(
    (initial?.target_industries ?? []).join(', '),
  );
  const [sizes, setSizes] = useState<string[]>(initial?.target_company_sizes ?? ['11-50', '51-200']);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const toggleSize = (sz: string) => {
    setSizes((prev) => (prev.includes(sz) ? prev.filter((x) => x !== sz) : [...prev, sz]));
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSaving(true);
    try {
      const splitCsv = (val: string) =>
        val
          .split(',')
          .map((s) => s.trim())
          .filter(Boolean);

      await onSave({
        name: name.trim(),
        website_url: websiteUrl.trim() || null,
        industry: industry.trim(),
        niche: niche.trim(),
        business_description: businessDescription.trim(),
        product_details: productDetails.trim(),
        geo_targets: splitCsv(geoInput),
        target_industries: splitCsv(targetIndInput),
        target_company_sizes: sizes,
      });
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save project.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-[#1C1B18]/40 backdrop-blur-sm flex items-center justify-center p-4">
      <div className="bg-white border border-[#E6E4DD] rounded-2xl w-full max-w-2xl max-h-[90vh] overflow-y-auto shadow-xl">
        <div className="sticky top-0 bg-white border-b border-[#E6E4DD] px-6 py-4 flex items-center justify-between">
          <div>
            <h2 className="font-headline text-base font-semibold text-[#1C1B18]">
              {initial ? 'Edit Project Workspace' : 'Create Project Workspace'}
            </h2>
            <p className="text-xs text-[#5C605C]">
              Each project maintains isolated leads, AI keys, opportunities, and outreach campaigns.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-lg text-[#5C605C] hover:bg-[#F4F4F0]"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-6 space-y-4">
          {error && (
            <div className="px-3.5 py-2.5 rounded-lg bg-[#FFF4F1] border border-[#F5C2B4] text-xs text-[#9E422C]">
              {error}
            </div>
          )}

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-medium text-[#1C1B18] mb-1">
                Project Name *
              </label>
              <input
                type="text"
                required
                minLength={2}
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="e.g., B2B Dental Booking SaaS"
                className="w-full h-9 px-3 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs focus:outline-none focus:border-[#1C1B18]"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-[#1C1B18] mb-1">
                Business Website URL
              </label>
              <input
                type="text"
                value={websiteUrl}
                onChange={(e) => setWebsiteUrl(e.target.value)}
                placeholder="https://yourproduct.com"
                className="w-full h-9 px-3 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs focus:outline-none focus:border-[#1C1B18]"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-medium text-[#1C1B18] mb-1">
                Industry
              </label>
              <input
                type="text"
                value={industry}
                onChange={(e) => setIndustry(e.target.value)}
                placeholder="e.g., Healthcare Software"
                className="w-full h-9 px-3 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs focus:outline-none focus:border-[#1C1B18]"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-[#1C1B18] mb-1">
                Niche / Focus
              </label>
              <input
                type="text"
                value={niche}
                onChange={(e) => setNiche(e.target.value)}
                placeholder="e.g., Independent dental clinics"
                className="w-full h-9 px-3 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs focus:outline-none focus:border-[#1C1B18]"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium text-[#1C1B18] mb-1">
              Business Description (Plain English)
            </label>
            <textarea
              rows={3}
              value={businessDescription}
              onChange={(e) => setBusinessDescription(e.target.value)}
              placeholder="Describe what your company does, who you serve, and the problems you solve..."
              className="w-full p-3 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs focus:outline-none focus:border-[#1C1B18]"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-[#1C1B18] mb-1">
              Product &amp; Service Details
            </label>
            <textarea
              rows={2}
              value={productDetails}
              onChange={(e) => setProductDetails(e.target.value)}
              placeholder="Core features, pricing tier, differentiators, integrations..."
              className="w-full p-3 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs focus:outline-none focus:border-[#1C1B18]"
            />
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-medium text-[#1C1B18] mb-1">
                Geographical Targeting (comma-separated)
              </label>
              <input
                type="text"
                value={geoInput}
                onChange={(e) => setGeoInput(e.target.value)}
                placeholder="India, United Kingdom, Austin TX"
                className="w-full h-9 px-3 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs focus:outline-none focus:border-[#1C1B18]"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-[#1C1B18] mb-1">
                Target Industries (comma-separated)
              </label>
              <input
                type="text"
                value={targetIndInput}
                onChange={(e) => setTargetIndInput(e.target.value)}
                placeholder="Dental Clinics, Physiotherapy, Medical Spas"
                className="w-full h-9 px-3 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs focus:outline-none focus:border-[#1C1B18]"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium text-[#1C1B18] mb-2">
              Target Company Size
            </label>
            <div className="flex flex-wrap gap-2">
              {SIZE_OPTIONS.map((sz) => {
                const selected = sizes.includes(sz);
                return (
                  <button
                    key={sz}
                    type="button"
                    onClick={() => toggleSize(sz)}
                    className={`px-3 py-1 rounded-full text-xs font-mono transition-colors border ${
                      selected
                        ? 'bg-[#1C1B18] text-white border-[#1C1B18]'
                        : 'bg-[#FAF9F6] text-[#5C605C] border-[#E6E4DD] hover:border-[#1C1B18]'
                    }`}
                  >
                    {sz}
                  </button>
                );
              })}
            </div>
          </div>

          <div className="pt-4 border-t border-[#E6E4DD] flex items-center justify-end gap-2.5">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 rounded-full text-xs font-medium text-[#5C605C] hover:bg-[#F4F4F0]"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={saving}
              className="px-5 py-2 rounded-full text-xs font-medium bg-[#1C1B18] text-[#FAF9F6] hover:opacity-90 disabled:opacity-60"
            >
              {saving ? 'Saving...' : initial ? 'Save Changes' : 'Create Project'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
