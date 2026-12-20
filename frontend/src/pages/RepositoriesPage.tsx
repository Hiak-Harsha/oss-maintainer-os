import { useEffect, useState } from 'react';
import { api, ReadinessAssessment, Repository, RepositoryScan, SecurityFinding } from '../api/client';

export default function RepositoriesPage({
  repos,
  selectedRepoId,
  onSelectRepo,
  readiness,
  onAssessReadiness,
  runAction,
}: {
  repos: Repository[];
  selectedRepoId: number | null;
  onSelectRepo: (id: number | null) => void;
  readiness: ReadinessAssessment | null;
  onAssessReadiness: (repoId: number) => Promise<void>;
  runAction: (fn: () => Promise<unknown>, successMessage?: string) => Promise<void>;
}) {
  const [scans, setScans] = useState<RepositoryScan[]>([]);
  const [findings, setFindings] = useState<SecurityFinding[]>([]);
  const selectedRepo = repos.find((r) => r.id === selectedRepoId) ?? null;

  useEffect(() => {
    if (selectedRepoId === null) {
      setScans([]);
      setFindings([]);
      return;
    }
    let cancelled = false;
    Promise.all([api.listScans(selectedRepoId), api.listSecurityFindings(selectedRepoId)])
      .then(([sc, fd]) => {
        if (!cancelled) {
          setScans(sc);
          setFindings(fd);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setScans([]);
          setFindings([]);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [selectedRepoId, readiness?.id]);

  const latestAst = scans[0]?.quality_metrics?.ast_analysis;

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
      <div className="rounded-[12px] border border-[#E4E4E0] bg-white p-5 lg:col-span-1">
        <div className="mb-4 flex items-center justify-between gap-2">
          <h2 className="editorial-heading text-lg font-semibold">Repository Inventory</h2>
          <button
            type="button"
            onClick={() => void runAction(() => api.importAccountRepos(), 'Account repositories imported.')}
            className="rounded-[8px] border border-[#E4E4E0] bg-[#F8F7F4] px-2.5 py-1 text-xs font-medium hover:border-[#1E3A5F]"
          >
            Import Account
          </button>
        </div>
        <div className="space-y-3">
          {repos.map((r) => (
            <div
              key={r.id}
              onClick={() => onSelectRepo(r.id)}
              className={`cursor-pointer rounded-[12px] border p-4 transition ${
                selectedRepoId === r.id ? 'border-[#1E3A5F] bg-[#F4F6F9]' : 'border-[#E4E4E0] hover:bg-[#FAF9F6]'
              }`}
            >
              <div className="flex items-center justify-between">
                <span className="font-medium text-sm">{r.full_name}</span>
                <span className="rounded bg-[#F1F0EC] px-2 py-0.5 text-xs">{r.primary_language || 'Mixed'}</span>
              </div>
              <p className="mt-1 text-xs text-[#52525B]">{r.description || 'No description synced'}</p>
              <div className="mt-3 flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={(e) => {
                    e.stopPropagation();
                    void runAction(() => api.syncRepo(r.id), `Synced ${r.full_name} from GitHub.`);
                  }}
                  className="rounded-[8px] border border-[#E4E4E0] bg-white px-2.5 py-1 text-xs hover:border-[#1E3A5F]"
                >
                  Sync GitHub
                </button>
                <button
                  type="button"
                  onClick={(e) => {
                    e.stopPropagation();
                    onSelectRepo(r.id);
                    void onAssessReadiness(r.id);
                  }}
                  className="rounded-[8px] bg-[#1E3A5F] px-2.5 py-1 text-xs text-white"
                >
                  Audit Readiness
                </button>
                <button
                  type="button"
                  onClick={(e) => {
                    e.stopPropagation();
                    void runAction(async () => {
                      await api.deleteRepo(r.id);
                      if (selectedRepoId === r.id) onSelectRepo(null);
                    }, `Removed ${r.full_name} from active governance.`);
                  }}
                  className="rounded-[8px] border border-red-200 bg-white px-2.5 py-1 text-xs text-red-700 hover:bg-red-50"
                >
                  Remove
                </button>
              </div>
            </div>
          ))}
        </div>
      </div>

      <div className="space-y-6 lg:col-span-2">
        <div className="rounded-[12px] border border-[#E4E4E0] bg-white p-6">
          <h2 className="editorial-heading mb-4 text-lg font-semibold">
            14-Criterion Contribution Readiness Report{selectedRepo ? ` — ${selectedRepo.full_name}` : ''}
          </h2>
          {!readiness ? (
            <p className="text-sm text-[#52525B]">Select a repository and click &ldquo;Audit Readiness&rdquo; to generate a measurable report.</p>
          ) : (
            <div className="space-y-5">
              <div className="flex flex-wrap items-center justify-between gap-4 rounded-[12px] border border-[#E4E4E0] bg-[#F8F7F4] p-4">
                <div>
                  <p className="text-xs uppercase tracking-wider text-[#52525B]">Overall Readiness</p>
                  <p className="editorial-heading text-3xl font-bold text-[#1E3A5F]">{readiness.overall_score}/100</p>
                </div>
                <span className="rounded-full bg-[#1E3A5F] px-3 py-1 text-xs font-medium uppercase text-white">
                  {readiness.readiness_tier.replace('_', ' ')}
                </span>
              </div>
              <div className="space-y-2">
                {readiness.criteria_results.map((c) => (
                  <div key={c.id} className="flex items-start justify-between gap-4 rounded-[10px] border border-[#E4E4E0] p-3 text-sm">
                    <div>
                      <p className="font-medium">
                        <span className="mr-2 font-mono text-xs text-[#52525B]">{c.id}</span>
                        {c.name}
                      </p>
                      <p className="mt-0.5 text-xs text-[#52525B]">{c.evidence}</p>
                      {c.status !== 'pass' && <p className="mt-1 text-xs text-[#1E3A5F]">Fix: {c.remediation}</p>}
                    </div>
                    <span
                      className={`rounded px-2 py-0.5 text-xs font-medium uppercase ${
                        c.status === 'pass'
                          ? 'bg-emerald-100 text-emerald-800'
                          : c.status === 'partial'
                          ? 'bg-amber-100 text-amber-800'
                          : 'bg-red-100 text-red-800'
                      }`}
                    >
                      {c.status}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
          <div className="rounded-[12px] border border-[#E4E4E0] bg-white p-5">
            <h3 className="editorial-heading mb-3 text-base font-semibold">AST Deep Scan Metrics</h3>
            {!latestAst ? (
              <p className="text-xs text-[#52525B]">Attach a local workspace path and scan a Python repo to inspect AST quality metrics.</p>
            ) : (
              <dl className="grid grid-cols-2 gap-2 text-xs">
                <div className="rounded bg-[#F8F7F4] p-2">
                  <dt className="text-[#52525B]">Files Analyzed</dt>
                  <dd className="font-semibold text-sm">{latestAst.python_files_analyzed}</dd>
                </div>
                <div className="rounded bg-[#F8F7F4] p-2">
                  <dt className="text-[#52525B]">Functions</dt>
                  <dd className="font-semibold text-sm">{latestAst.total_functions}</dd>
                </div>
                <div className="rounded bg-[#F8F7F4] p-2">
                  <dt className="text-[#52525B]">Complex (&ge;10)</dt>
                  <dd className="font-semibold text-sm">{latestAst.complex_functions_count}</dd>
                </div>
                <div className="rounded bg-[#F8F7F4] p-2">
                  <dt className="text-[#52525B]">Bare Excepts</dt>
                  <dd className="font-semibold text-sm">{latestAst.bare_excepts_count}</dd>
                </div>
                <div className="rounded bg-[#F8F7F4] p-2">
                  <dt className="text-[#52525B]">Missing Docstrings</dt>
                  <dd className="font-semibold text-sm">{latestAst.missing_public_docstrings}</dd>
                </div>
                <div className="rounded bg-[#F8F7F4] p-2">
                  <dt className="text-[#52525B]">Unsafe Calls</dt>
                  <dd className="font-semibold text-sm text-red-700">{latestAst.unsafe_calls.length}</dd>
                </div>
              </dl>
            )}
          </div>

          <div className="rounded-[12px] border border-[#E4E4E0] bg-white p-5">
            <h3 className="editorial-heading mb-3 text-base font-semibold">Security Findings ({findings.length})</h3>
            {findings.length === 0 ? (
              <p className="text-xs text-[#52525B]">No open static/policy security findings recorded for this repository.</p>
            ) : (
              <div className="max-h-56 space-y-2 overflow-auto">
                {findings.map((f) => (
                  <div key={f.id} className="rounded-[8px] border border-[#E4E4E0] p-2.5 text-xs">
                    <div className="flex items-center justify-between font-medium">
                      <span>{f.title}</span>
                      <span className="rounded bg-red-50 px-1.5 py-0.5 text-[10px] uppercase text-red-700">{f.severity}</span>
                    </div>
                    <p className="mt-0.5 text-[#52525B]">{f.description}</p>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
