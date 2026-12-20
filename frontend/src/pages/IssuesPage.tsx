import { useState } from 'react';
import { X } from 'lucide-react';
import { api, GoodFirstIssueDraft, IssueImprovement, IssueItem, IssueMentorship, Repository } from '../api/client';

export default function IssuesPage({
  issues,
  repos,
  selectedRepoId,
  runAction,
  setError,
}: {
  issues: IssueItem[];
  repos: Repository[];
  selectedRepoId: number | null;
  runAction: (fn: () => Promise<unknown>, successMessage?: string) => Promise<void>;
  setError: (msg: string | null) => void;
}) {
  const [openOnly, setOpenOnly] = useState(true);
  const [filterRepoId, setFilterRepoId] = useState<number | 'all'>('all');
  const [mentorship, setMentorship] = useState<IssueMentorship | null>(null);
  const [improvement, setImprovement] = useState<IssueImprovement | null>(null);
  const [gfiDrafts, setGfiDrafts] = useState<GoodFirstIssueDraft[] | null>(null);

  const repoNameById = new Map(repos.map((r) => [r.id, r.full_name]));
  const filtered = issues.filter(
    (i) => (!openOnly || i.state === 'open') && (filterRepoId === 'all' || i.repository_id === filterRepoId)
  );

  return (
    <div className="space-y-6">
      <div className="rounded-[12px] border border-[#E4E4E0] bg-white p-6">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <h2 className="editorial-heading text-lg font-semibold">Issue Intelligence & Quality Auditor ({filtered.length})</h2>
          <div className="flex flex-wrap items-center gap-2">
            <select
              value={filterRepoId}
              onChange={(e) => setFilterRepoId(e.target.value === 'all' ? 'all' : Number(e.target.value))}
              className="rounded-[8px] border border-[#E4E4E0] bg-white px-2.5 py-1.5 text-xs"
            >
              <option value="all">All Repositories</option>
              {repos.map((r) => (
                <option key={r.id} value={r.id}>{r.full_name}</option>
              ))}
            </select>
            <label className="flex items-center gap-1.5 text-xs text-[#52525B]">
              <input type="checkbox" checked={openOnly} onChange={(e) => setOpenOnly(e.target.checked)} />
              Open only
            </label>
            {selectedRepoId && (
              <>
                <button
                  type="button"
                  onClick={() =>
                    void api
                      .getGoodFirstIssueDrafts(selectedRepoId)
                      .then(setGfiDrafts)
                      .catch((e) => setError(e instanceof Error ? e.message : 'Failed to draft starter issues'))
                  }
                  className="rounded-[10px] border border-[#1E3A5F] bg-white px-3 py-1.5 text-xs font-medium text-[#1E3A5F]"
                >
                  Draft Starter Issues
                </button>
                <button
                  type="button"
                  onClick={() =>
                    void runAction(
                      () => api.auditRepoIssues(selectedRepoId),
                      `Audited issues for ${repoNameById.get(selectedRepoId) ?? 'selected repo'}.`
                    )
                  }
                  className="rounded-[10px] bg-[#1E3A5F] px-3.5 py-1.5 text-xs font-medium text-white"
                >
                  Audit Selected Repo Issues
                </button>
              </>
            )}
          </div>
        </div>

        {filtered.length === 0 ? (
          <p className="text-sm text-[#52525B]">No matching issues found for the current filter.</p>
        ) : (
          <div className="divide-y divide-[#E4E4E0]">
            {filtered.map((i) => (
              <div key={i.id} className="flex flex-wrap items-center justify-between gap-4 py-3.5">
                <div>
                  <p className="text-sm font-medium">
                    <span className="mr-2 rounded bg-[#F4F6F9] px-1.5 py-0.5 font-mono text-[11px] text-[#1E3A5F]">
                      {repoNameById.get(i.repository_id)?.split('/')[1] ?? `repo#${i.repository_id}`}
                    </span>
                    #{i.number} {i.title}
                  </p>
                  <p className="mt-0.5 text-xs text-[#52525B]">
                    State: {i.state} · Category: {i.category} · Difficulty: {i.difficulty} · Quality: {i.quality_score}/100
                  </p>
                  {i.recommended_action && <p className="mt-0.5 text-xs text-[#1E3A5F]">{i.recommended_action}</p>}
                </div>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() =>
                      void api
                        .getIssueImprovement(i.id)
                        .then(setImprovement)
                        .catch((e) => setError(e instanceof Error ? e.message : 'Failed to load improvement template'))
                    }
                    className="rounded-[8px] border border-[#E4E4E0] bg-white px-2.5 py-1 text-xs hover:border-[#1E3A5F]"
                  >
                    Improve
                  </button>
                  <button
                    type="button"
                    onClick={() =>
                      void api
                        .getIssueMentorship(i.id)
                        .then(setMentorship)
                        .catch((e) => setError(e instanceof Error ? e.message : 'Failed to load mentorship guide'))
                    }
                    className="rounded-[8px] border border-[#E4E4E0] bg-white px-2.5 py-1 text-xs hover:border-[#1E3A5F]"
                  >
                    Mentorship
                  </button>
                  <span className="rounded bg-[#F1F0EC] px-2.5 py-1 text-xs font-medium uppercase">{i.severity}</span>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {gfiDrafts && (
        <div className="rounded-[12px] border border-[#E4E4E0] bg-white p-6 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="editorial-heading text-base font-semibold">Auto-Drafted &ldquo;good first issue&rdquo; Proposals</h3>
            <button type="button" onClick={() => setGfiDrafts(null)} className="text-xs underline">Close</button>
          </div>
          {gfiDrafts.map((d, idx) => (
            <div key={idx} className="rounded-[10px] border border-[#E4E4E0] bg-[#F8F7F4] p-3 text-xs space-y-1">
              <p className="font-medium text-sm">{d.title}</p>
              <p className="text-[#52525B]">{d.rationale}</p>
              <ul className="list-disc pl-5">{d.acceptance_criteria.map((a, i) => <li key={i}>{a}</li>)}</ul>
            </div>
          ))}
        </div>
      )}

      {mentorship && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/30 px-4">
          <div className="w-full max-w-lg space-y-4 rounded-[12px] border border-[#E4E4E0] bg-white p-6 shadow-xl">
            <div className="flex items-center justify-between">
              <h3 className="editorial-heading text-lg font-semibold">Mentorship Guide — #{mentorship.issue_number}</h3>
              <button type="button" onClick={() => setMentorship(null)}><X className="h-4 w-4 text-[#52525B]" /></button>
            </div>
            <p className="text-sm font-medium">{mentorship.title}</p>
            <p className="text-xs text-[#52525B]">{mentorship.problem_explanation}</p>
            <div>
              <p className="text-xs font-semibold uppercase text-[#52525B]">Suggested Investigation</p>
              <ul className="mt-1 list-disc pl-5 text-xs">{mentorship.suggested_investigation.map((s, idx) => <li key={idx}>{s}</li>)}</ul>
            </div>
            <div>
              <p className="text-xs font-semibold uppercase text-[#52525B]">Acceptance Criteria</p>
              <ul className="mt-1 list-disc pl-5 text-xs">{mentorship.acceptance_criteria.map((a, idx) => <li key={idx}>{a}</li>)}</ul>
            </div>
          </div>
        </div>
      )}

      {improvement && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/30 px-4">
          <div className="w-full max-w-lg space-y-3 rounded-[12px] border border-[#E4E4E0] bg-white p-6 shadow-xl">
            <div className="flex items-center justify-between">
              <h3 className="editorial-heading text-lg font-semibold">Issue Improvement Template — #{improvement.number}</h3>
              <button type="button" onClick={() => setImprovement(null)}><X className="h-4 w-4 text-[#52525B]" /></button>
            </div>
            <p className="text-xs text-[#52525B]">
              Quality: {improvement.quality_score}/100 · Missing: {improvement.missing_information.join(', ') || 'None'}
            </p>
            <pre className="max-h-64 overflow-auto rounded bg-[#F8F7F4] p-3 font-mono text-xs">{improvement.suggested_template}</pre>
          </div>
        </div>
      )}
    </div>
  );
}
