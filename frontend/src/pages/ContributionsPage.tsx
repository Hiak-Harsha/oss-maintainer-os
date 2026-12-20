import { useState } from 'react';
import { X } from 'lucide-react';
import { api, ContributorItem, Repository } from '../api/client';

export default function ContributionsPage({
  contributors,
  repos,
  selectedRepoId,
  runAction,
  setError,
}: {
  contributors: ContributorItem[];
  repos: Repository[];
  selectedRepoId: number | null;
  runAction: (fn: () => Promise<unknown>, successMessage?: string) => Promise<void>;
  setError: (msg: string | null) => void;
}) {
  const [login, setLogin] = useState('');
  const [level, setLevel] = useState('beginner');
  const [skillsText, setSkillsText] = useState('python, docs');
  const [recsModal, setRecsModal] = useState<{
    login: string;
    items: Array<{ issue_id: number; number: number; title: string; difficulty: string; match_score: number; difficulty_rationale: string }>;
  } | null>(null);
  const [onboardingModal, setOnboardingModal] = useState<{
    repository: string;
    contributor: string;
    architecture_overview: string;
    local_setup_steps: string[];
    contribution_guidelines: string[];
    pre_pr_checklist: string[];
  } | null>(null);

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!login.trim()) return;
    await runAction(
      () =>
        api.createContributor({
          login: login.trim(),
          experience_level: level,
          skills: skillsText
            .split(',')
            .map((s) => s.trim())
            .filter(Boolean),
        }),
      `Saved contributor profile @${login.trim()}.`
    );
    setLogin('');
  };

  return (
    <div className="space-y-6">
      <form onSubmit={handleAdd} className="flex flex-wrap items-end gap-3 rounded-[12px] border border-[#E4E4E0] bg-white p-5">
        <div>
          <label className="mb-1 block text-xs font-medium text-[#52525B]">GitHub Username</label>
          <input
            type="text"
            required
            value={login}
            onChange={(e) => setLogin(e.target.value)}
            placeholder="e.g. alice-dev"
            className="rounded-[8px] border border-[#E4E4E0] px-3 py-1.5 text-sm"
          />
        </div>
        <div>
          <label className="mb-1 block text-xs font-medium text-[#52525B]">Experience</label>
          <select value={level} onChange={(e) => setLevel(e.target.value)} className="rounded-[8px] border border-[#E4E4E0] bg-white px-3 py-1.5 text-sm">
            <option value="beginner">Beginner</option>
            <option value="intermediate">Intermediate</option>
            <option value="advanced">Advanced</option>
            <option value="expert">Expert</option>
          </select>
        </div>
        <div className="min-w-[200px] flex-1">
          <label className="mb-1 block text-xs font-medium text-[#52525B]">Skills (comma-separated)</label>
          <input
            type="text"
            value={skillsText}
            onChange={(e) => setSkillsText(e.target.value)}
            className="w-full rounded-[8px] border border-[#E4E4E0] px-3 py-1.5 text-sm"
          />
        </div>
        <button type="submit" className="rounded-[8px] bg-[#1E3A5F] px-4 py-1.5 text-sm font-medium text-white">
          Add / Update Contributor
        </button>
      </form>

      <div className="rounded-[12px] border border-[#E4E4E0] bg-white p-6">
        <h2 className="editorial-heading mb-4 text-lg font-semibold">Contributor Directory & Mentorship</h2>
        {contributors.length === 0 ? (
          <p className="text-sm text-[#52525B]">No contributors tracked yet. Add a contributor above or sync a repository.</p>
        ) : (
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
            {contributors.map((c) => (
              <div key={c.id} className="rounded-[12px] border border-[#E4E4E0] p-4 space-y-2">
                <p className="font-medium">@{c.login}</p>
                <p className="text-xs text-[#52525B]">
                  Level: {c.experience_level} · Onboarding: {c.onboarding_status}
                </p>
                <p className="text-xs">
                  PRs Submitted: {c.prs_submitted} · Merged: {c.prs_merged}
                </p>
                <div className="flex flex-wrap gap-2 pt-2">
                  <button
                    type="button"
                    onClick={() =>
                      void api
                        .getContributorRecommendations(c.id)
                        .then((items) => setRecsModal({ login: c.login, items }))
                        .catch((e) => setError(e instanceof Error ? e.message : 'Failed to load recommendations'))
                    }
                    className="rounded-[8px] border border-[#E4E4E0] px-2.5 py-1 text-xs hover:border-[#1E3A5F]"
                  >
                    Match Issues
                  </button>
                  {selectedRepoId && repos.length > 0 && (
                    <button
                      type="button"
                      onClick={() =>
                        void api
                          .onboardContributor(selectedRepoId, c.id)
                          .then(setOnboardingModal)
                          .catch((e) => setError(e instanceof Error ? e.message : 'Failed to generate onboarding guide'))
                      }
                      className="rounded-[8px] bg-[#1E3A5F] px-2.5 py-1 text-xs text-white"
                    >
                      Onboard Guide
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {recsModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/30 px-4">
          <div className="w-full max-w-lg rounded-[12px] border border-[#E4E4E0] bg-white p-6 shadow-xl space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="editorial-heading text-lg font-semibold">Recommended Issues — @{recsModal.login}</h3>
              <button type="button" onClick={() => setRecsModal(null)}><X className="h-4 w-4 text-[#52525B]" /></button>
            </div>
            {recsModal.items.length === 0 ? (
              <p className="text-xs text-[#52525B]">No open issues available to match.</p>
            ) : (
              <div className="max-h-72 space-y-2 overflow-auto">
                {recsModal.items.map((item) => (
                  <div key={item.issue_id} className="rounded-[8px] border border-[#E4E4E0] p-3 text-xs">
                    <p className="font-medium">#{item.number} {item.title} ({item.match_score}% match)</p>
                    <p className="mt-0.5 text-[#52525B]">{item.difficulty_rationale}</p>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {onboardingModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/30 px-4">
          <div className="w-full max-w-lg rounded-[12px] border border-[#E4E4E0] bg-white p-6 shadow-xl space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="editorial-heading text-lg font-semibold">
                Onboarding: @{onboardingModal.contributor} → {onboardingModal.repository}
              </h3>
              <button type="button" onClick={() => setOnboardingModal(null)}><X className="h-4 w-4 text-[#52525B]" /></button>
            </div>
            <p className="text-xs text-[#52525B]">{onboardingModal.architecture_overview}</p>
            <div>
              <p className="text-xs font-semibold uppercase text-[#52525B]">Local Setup</p>
              <ul className="mt-1 list-disc pl-5 text-xs">{onboardingModal.local_setup_steps.map((s, idx) => <li key={idx}>{s}</li>)}</ul>
            </div>
            <div>
              <p className="text-xs font-semibold uppercase text-[#52525B]">Pre-PR Checklist</p>
              <ul className="mt-1 list-disc pl-5 text-xs">{onboardingModal.pre_pr_checklist.map((s, idx) => <li key={idx}>{s}</li>)}</ul>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
