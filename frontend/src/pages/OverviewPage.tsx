import { PortfolioOverview } from '../api/client';

export default function OverviewPage({
  overview,
  reposCount,
  unreadCount,
  onOpenRepo,
  onGoRepositories,
  onRegisterRepo,
}: {
  overview: PortfolioOverview | null;
  reposCount: number;
  unreadCount: number;
  onOpenRepo: (repoId: number) => void;
  onGoRepositories: () => void;
  onRegisterRepo: () => void;
}) {
  return (
    <div className="space-y-8">
      <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Connected Repositories" value={String(overview?.repositories_count ?? reposCount)} />
        <StatCard label="Avg Readiness Score" value={`${overview?.average_readiness_score ?? 0}/100`} />
        <StatCard label="Open Issues / PRs" value={`${overview?.open_issues_total ?? 0} / ${overview?.pending_prs_total ?? 0}`} />
        <StatCard label="Unread Alerts" value={String(overview?.unread_alerts_count ?? unreadCount)} />
      </div>

      <div className="rounded-[12px] border border-[#E4E4E0] bg-white p-6">
        <div className="mb-4 flex items-center justify-between">
          <h2 className="editorial-heading text-lg font-semibold">Portfolio Health & Readiness</h2>
          <button type="button" onClick={onGoRepositories} className="text-sm font-medium text-[#1E3A5F] hover:underline">
            Inspect all repositories →
          </button>
        </div>
        {reposCount === 0 ? (
          <div className="rounded-[12px] border border-dashed border-[#E4E4E0] p-8 text-center">
            <p className="font-medium text-[#18181B]">No repositories connected yet</p>
            <p className="mt-1 text-sm text-[#52525B]">
              Register a GitHub repository or local project path to run an evidence-backed readiness audit.
            </p>
            <button type="button" onClick={onRegisterRepo} className="mt-4 rounded-[10px] bg-[#1E3A5F] px-4 py-2 text-sm font-medium text-white">
              Register Repository
            </button>
          </div>
        ) : (
          <div className="divide-y divide-[#E4E4E0]">
            {(overview?.repositories ?? []).map((r) => (
              <div
                key={r.repository_id}
                onClick={() => onOpenRepo(r.repository_id)}
                className="flex cursor-pointer flex-wrap items-center justify-between gap-4 rounded-[8px] px-2 py-4 hover:bg-[#FAF9F6]"
              >
                <div>
                  <p className="font-medium text-[#18181B]">{r.full_name}</p>
                  <p className="text-xs text-[#52525B]">
                    Open Issues: {r.issues_open} · Open PRs: {r.prs_open} · Merge Rate: {r.pr_merge_rate}%
                    {r.avg_merge_hours != null ? ` · Avg Merge: ${r.avg_merge_hours}h` : ''}
                  </p>
                </div>
                <div className="flex items-center gap-3">
                  <ScorePill label="Health" score={r.project_health_score} />
                  <ScorePill label="Readiness" score={r.health_components.contribution_readiness_score} />
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

function StatCard({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-[12px] border border-[#E4E4E0] bg-white p-5">
      <p className="text-xs font-medium uppercase tracking-wider text-[#52525B]">{label}</p>
      <p className="editorial-heading mt-2 text-2xl font-bold text-[#18181B]">{value}</p>
    </div>
  );
}

function ScorePill({ label, score }: { label: string; score: number }) {
  return (
    <span className="rounded-[8px] border border-[#E4E4E0] bg-[#F8F7F4] px-3 py-1 text-xs font-medium">
      {label}: <strong className="text-[#1E3A5F]">{score}/100</strong>
    </span>
  );
}
