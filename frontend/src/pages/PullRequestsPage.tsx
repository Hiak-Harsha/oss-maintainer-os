import { useState } from 'react';
import { X } from 'lucide-react';
import { api, PRReviewItem, PullRequestItem, Repository } from '../api/client';

export default function PullRequestsPage({
  prs,
  repos,
  runAction,
  setBotFeedback,
  setError,
}: {
  prs: PullRequestItem[];
  repos: Repository[];
  runAction: (fn: () => Promise<unknown>, successMessage?: string) => Promise<void>;
  setBotFeedback: (msg: string | null) => void;
  setError: (msg: string | null) => void;
}) {
  const [openOnly, setOpenOnly] = useState(true);
  const [filterRepoId, setFilterRepoId] = useState<number | 'all'>('all');
  const [reviewModal, setReviewModal] = useState<PullRequestItem | null>(null);
  const [existingReviews, setExistingReviews] = useState<PRReviewItem[]>([]);
  const [reviewState, setReviewState] = useState('commented');
  const [summary, setSummary] = useState('');
  const [testsAdded, setTestsAdded] = useState(false);
  const [docsUpdated, setDocsUpdated] = useState(false);
  const [securityOk, setSecurityOk] = useState(true);

  const repoNameById = new Map(repos.map((r) => [r.id, r.full_name]));
  const filtered = prs.filter(
    (p) => (!openOnly || p.state === 'open') && (filterRepoId === 'all' || p.repository_id === filterRepoId)
  );

  const openReviewModal = (pr: PullRequestItem) => {
    setReviewModal(pr);
    setSummary('');
    void api
      .listPRReviews(pr.id)
      .then(setExistingReviews)
      .catch(() => setExistingReviews([]));
  };

  const submitReview = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!reviewModal) return;
    await runAction(
      () =>
        api.submitPRReview(reviewModal.id, {
          reviewer_login: 'local-maintainer',
          review_state: reviewState,
          summary,
          checklist_results: {
            tests_added: testsAdded,
            docs_updated: docsUpdated,
            security_ok: securityOk,
          },
        }),
      `Recorded ${reviewState} review checklist for PR #${reviewModal.number}.`
    );
    setReviewModal(null);
  };

  return (
    <div className="rounded-[12px] border border-[#E4E4E0] bg-white p-6">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <h2 className="editorial-heading text-lg font-semibold">Pull Request Intelligence & Review Queue ({filtered.length})</h2>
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
        </div>
      </div>

      {filtered.length === 0 ? (
        <p className="text-sm text-[#52525B]">No matching pull requests found for the current filter.</p>
      ) : (
        <div className="space-y-4">
          {filtered.map((pr) => (
            <div key={pr.id} className="rounded-[12px] border border-[#E4E4E0] p-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <p className="font-medium">
                    <span className="mr-2 rounded bg-[#F4F6F9] px-1.5 py-0.5 font-mono text-[11px] text-[#1E3A5F]">
                      {repoNameById.get(pr.repository_id)?.split('/')[1] ?? `repo#${pr.repository_id}`}
                    </span>
                    PR #{pr.number}: {pr.title}
                  </p>
                  <p className="mt-0.5 text-xs text-[#52525B]">
                    State: {pr.state} · Branch: <span className="font-mono">{pr.head_branch}</span> · CI: {pr.ci_status} · Risk: {pr.risk_score}/100
                  </p>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="rounded bg-[#F1F0EC] px-2.5 py-1 text-xs font-medium">{pr.readiness_status}</span>
                  <button
                    type="button"
                    onClick={() => void runAction(() => api.analyzePR(pr.id), `Analyzed PR #${pr.number}.`)}
                    className="rounded-[8px] bg-[#1E3A5F] px-3 py-1.5 text-xs text-white"
                  >
                    Analyze PR
                  </button>
                  <button
                    type="button"
                    onClick={() => openReviewModal(pr)}
                    className="rounded-[8px] border border-[#1E3A5F] bg-white px-3 py-1.5 text-xs text-[#1E3A5F]"
                  >
                    Review Checklist
                  </button>
                  <button
                    type="button"
                    onClick={() =>
                      void api
                        .postPRComment(pr.id)
                        .then((r) => setBotFeedback(`Bot comment ${r.status}: ${r.comment_url ?? ''}`))
                        .catch((e) => setError(e instanceof Error ? e.message : 'Comment failed'))
                    }
                    className="rounded-[8px] border border-[#E4E4E0] bg-white px-3 py-1.5 text-xs hover:border-[#1E3A5F]"
                  >
                    Post Bot Comment
                  </button>
                </div>
              </div>
              {pr.deterministic_findings.length > 0 && (
                <div className="mt-3 space-y-1 border-t border-[#E4E4E0] pt-2">
                  {pr.deterministic_findings.map((f, idx) => (
                    <p key={idx} className="text-xs text-red-700">
                      [{f.severity.toUpperCase()}] {f.problem} — {f.suggestion}
                    </p>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {reviewModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/30 px-4">
          <form onSubmit={submitReview} className="w-full max-w-lg space-y-4 rounded-[12px] border border-[#E4E4E0] bg-white p-6 shadow-xl">
            <div className="flex items-center justify-between">
              <h3 className="editorial-heading text-lg font-semibold">Review Checklist — PR #{reviewModal.number}</h3>
              <button type="button" onClick={() => setReviewModal(null)}><X className="h-4 w-4 text-[#52525B]" /></button>
            </div>
            <div className="flex flex-col gap-2 text-xs">
              <label className="flex items-center gap-2"><input type="checkbox" checked={testsAdded} onChange={(e) => setTestsAdded(e.target.checked)} /> Tests added/updated and passing</label>
              <label className="flex items-center gap-2"><input type="checkbox" checked={docsUpdated} onChange={(e) => setDocsUpdated(e.target.checked)} /> Documentation updated</label>
              <label className="flex items-center gap-2"><input type="checkbox" checked={securityOk} onChange={(e) => setSecurityOk(e.target.checked)} /> No security or secret regressions</label>
            </div>
            <select value={reviewState} onChange={(e) => setReviewState(e.target.value)} className="w-full rounded-[8px] border border-[#E4E4E0] bg-white px-3 py-2 text-sm">
              <option value="commented">Commented</option>
              <option value="changes_requested">Changes Requested</option>
              <option value="approved">Approved</option>
            </select>
            <textarea
              value={summary}
              onChange={(e) => setSummary(e.target.value)}
              rows={3}
              placeholder="Summary feedback..."
              className="w-full rounded-[8px] border border-[#E4E4E0] px-3 py-2 text-sm"
            />
            {existingReviews.length > 0 && (
              <div className="max-h-32 space-y-1 overflow-auto border-t border-[#E4E4E0] pt-2 text-xs text-[#52525B]">
                <p className="font-semibold">Previous Reviews</p>
                {existingReviews.map((rv) => (
                  <p key={rv.id}>[{rv.review_state}] {rv.reviewer_login}: {rv.summary}</p>
                ))}
              </div>
            )}
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setReviewModal(null)} className="rounded-[8px] border border-[#E4E4E0] px-4 py-1.5 text-sm">Cancel</button>
              <button type="submit" className="rounded-[8px] bg-[#1E3A5F] px-4 py-1.5 text-sm font-medium text-white">Save Review</button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
