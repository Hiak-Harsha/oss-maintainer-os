import { useEffect, useState } from 'react';
import { FileCode2 } from 'lucide-react';
import { api, OrgCheckpointReport, PolicyItem, PolicyVersionItem, Repository } from '../api/client';

export default function GovernancePage({
  repos,
  selectedRepoId,
  onSelectRepo,
  runAction,
  setBotFeedback,
  setError,
}: {
  repos: Repository[];
  selectedRepoId: number | null;
  onSelectRepo: (id: number | null) => void;
  runAction: (fn: () => Promise<unknown>, successMessage?: string) => Promise<void>;
  setBotFeedback: (msg: string | null) => void;
  setError: (msg: string | null) => void;
}) {
  const [orgReports, setOrgReports] = useState<OrgCheckpointReport[]>([]);
  const [previews, setPreviews] = useState<Array<{ path: string; action: string; content: string }>>([]);
  const [policies, setPolicies] = useState<PolicyItem[]>([]);
  const [versions, setVersions] = useState<PolicyVersionItem[]>([]);
  const [compliance, setCompliance] = useState<{ compliance_rate: number; checks: Array<{ rule: string; status: string; evidence: string }> } | null>(null);
  const [newPolicyName, setNewPolicyName] = useState('');
  const [minApprovals, setMinApprovals] = useState(1);

  const repoNameById = new Map(repos.map((r) => [r.id, r.full_name]));

  const loadPolicies = () => {
    void api.listPolicies().then(setPolicies).catch(() => setPolicies([]));
  };

  useEffect(() => {
    loadPolicies();
  }, []);

  useEffect(() => {
    if (!selectedRepoId) {
      setCompliance(null);
      return;
    }
    void api.getRepoCompliance(selectedRepoId).then(setCompliance).catch(() => setCompliance(null));
  }, [selectedRepoId]);

  const handleCreatePolicy = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newPolicyName.trim()) return;
    await runAction(async () => {
      await api.createPolicy({
        name: newPolicyName.trim(),
        scope: selectedRepoId ? 'repository' : 'organization',
        repository_id: selectedRepoId,
        rules: { min_approvals: minApprovals },
      });
      setNewPolicyName('');
      loadPolicies();
    }, 'Created governance policy.');
  };

  return (
    <div className="space-y-6">
      <div className="rounded-[12px] border border-[#E4E4E0] bg-white p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="editorial-heading text-lg font-semibold">Organization Checkpoints & Enforcement Gates</h2>
            <p className="text-xs text-[#52525B]">Enforce 6 org-grade checkpoints across repositories and queue approval workflows when blocked.</p>
          </div>
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() =>
                void runAction(async () => {
                  const res = await api.enforceOrgCheckpoints(true);
                  setOrgReports(res.reports);
                }, 'Enforced checkpoints on active-contribution repositories.')
              }
              className="rounded-[10px] border border-[#E4E4E0] bg-[#F8F7F4] px-3.5 py-2 text-xs font-medium hover:border-[#1E3A5F]"
            >
              Enforce Active-Contribution Repos
            </button>
            <button
              type="button"
              onClick={() =>
                void runAction(async () => {
                  const res = await api.enforceOrgCheckpoints(false);
                  setOrgReports(res.reports);
                }, 'Enforced checkpoints across all org repositories.')
              }
              className="rounded-[10px] bg-[#1E3A5F] px-3.5 py-2 text-xs font-medium text-white"
            >
              Enforce All Org Repos
            </button>
          </div>
        </div>
        {orgReports.length > 0 && (
          <div className="space-y-3 pt-2">
            {orgReports.map((rep) => (
              <div key={rep.repository_id} className="rounded-[12px] border border-[#E4E4E0] p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-medium">{rep.full_name}</span>
                  <span className={`rounded px-2.5 py-0.5 text-xs font-medium ${rep.org_compliant ? 'bg-emerald-100 text-emerald-800' : 'bg-amber-100 text-amber-800'}`}>
                    {rep.checkpoints_passed}/{rep.checkpoints_total} Checkpoints Passed
                  </span>
                </div>
                <div className="mt-3 grid grid-cols-1 gap-2 md:grid-cols-2">
                  {rep.checkpoints.map((cp) => (
                    <div key={cp.id} className="rounded-[8px] border border-[#E4E4E0] bg-[#F8F7F4] p-2.5 text-xs">
                      <div className="flex items-center justify-between font-medium">
                        <span>{cp.name}</span>
                        <span className={cp.passed ? 'text-emerald-700' : 'text-red-700'}>{cp.passed ? 'PASS' : 'BLOCKED'}</span>
                      </div>
                      <p className="mt-0.5 text-[#52525B]">{cp.evidence}</p>
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="rounded-[12px] border border-[#E4E4E0] bg-white p-6 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="editorial-heading text-lg font-semibold">Governance Standards & Configuration Previews</h2>
          <div className="flex flex-wrap items-center gap-2">
            <select
              value={selectedRepoId ?? ''}
              onChange={(e) => onSelectRepo(e.target.value ? Number(e.target.value) : null)}
              className="rounded-[8px] border border-[#E4E4E0] bg-white px-2.5 py-1.5 text-xs"
            >
              {repos.map((r) => (
                <option key={r.id} value={r.id}>{r.full_name}</option>
              ))}
            </select>
            {selectedRepoId && (
              <>
                <button
                  type="button"
                  onClick={() =>
                    void api
                      .previewGovernance(selectedRepoId)
                      .then((r) => setPreviews(r.previews))
                      .catch((e) => setError(e instanceof Error ? e.message : 'Preview failed'))
                  }
                  className="flex items-center gap-2 rounded-[10px] border border-[#E4E4E0] bg-[#F8F7F4] px-3.5 py-2 text-xs font-medium hover:border-[#1E3A5F]"
                >
                  <FileCode2 className="h-4 w-4" />
                  <span>Generate Config Previews</span>
                </button>
                <button
                  type="button"
                  onClick={() =>
                    void runAction(
                      () => api.protectBranch(selectedRepoId),
                      `Org branch protection enabled on ${repoNameById.get(selectedRepoId) ?? 'repository'}.`
                    )
                  }
                  className="rounded-[10px] border border-[#1E3A5F] bg-white px-3.5 py-2 text-xs font-medium text-[#1E3A5F]"
                >
                  Protect Branch
                </button>
                <button
                  type="button"
                  onClick={() =>
                    void api
                      .applyGovernancePR(selectedRepoId)
                      .then((r) => setBotFeedback(`Governance Bot: ${r.status} ${r.pr_url ?? ''}`))
                      .catch((e) => setError(e instanceof Error ? e.message : 'Bot PR failed'))
                  }
                  className="rounded-[10px] bg-[#1E3A5F] px-3.5 py-2 text-xs font-medium text-white"
                >
                  Open Draft PR on GitHub
                </button>
              </>
            )}
          </div>
        </div>

        {compliance && (
          <div className="rounded-[10px] border border-[#E4E4E0] bg-[#F8F7F4] p-4 text-xs">
            <p className="font-semibold mb-2">Live Compliance Rate: {compliance.compliance_rate}%</p>
            <div className="grid grid-cols-1 gap-1.5 md:grid-cols-2">
              {compliance.checks.map((ch) => (
                <div key={ch.rule} className="flex items-center justify-between rounded bg-white px-2.5 py-1.5 border border-[#E4E4E0]">
                  <span className="font-mono">{ch.rule}</span>
                  <span className={ch.status === 'pass' ? 'text-emerald-700 font-semibold' : 'text-red-700 font-semibold'}>{ch.status.toUpperCase()}</span>
                </div>
              ))}
            </div>
          </div>
        )}

        {previews.length > 0 && (
          <div className="space-y-4">
            {previews.map((p) => (
              <div key={p.path} className="rounded-[12px] border border-[#E4E4E0] p-4">
                <div className="mb-2 flex items-center justify-between">
                  <span className="font-mono text-sm font-medium">{p.path}</span>
                  <span className="rounded bg-[#F1F0EC] px-2 py-0.5 text-xs">{p.action}</span>
                </div>
                <pre className="max-h-48 overflow-auto rounded bg-[#F8F7F4] p-3 font-mono text-xs">{p.content}</pre>
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="rounded-[12px] border border-[#E4E4E0] bg-white p-6 space-y-4">
        <h2 className="editorial-heading text-lg font-semibold">Policy Editor & Version History</h2>
        <form onSubmit={handleCreatePolicy} className="flex flex-wrap items-end gap-3">
          <input
            type="text"
            required
            value={newPolicyName}
            onChange={(e) => setNewPolicyName(e.target.value)}
            placeholder="Policy name (e.g. Strict Review Policy)"
            className="min-w-[240px] flex-1 rounded-[8px] border border-[#E4E4E0] px-3 py-1.5 text-sm"
          />
          <input
            type="number"
            min={1}
            max={6}
            value={minApprovals}
            onChange={(e) => setMinApprovals(Number(e.target.value))}
            className="w-24 rounded-[8px] border border-[#E4E4E0] px-3 py-1.5 text-sm"
          />
          <button type="submit" className="rounded-[8px] bg-[#1E3A5F] px-4 py-1.5 text-sm font-medium text-white">
            Create Policy
          </button>
        </form>
        <div className="divide-y divide-[#E4E4E0] text-xs">
          {policies.map((pol) => (
            <div key={pol.id} className="flex items-center justify-between py-2.5">
              <div>
                <p className="font-medium text-sm">{pol.name} <span className="text-xs text-[#52525B]">({pol.scope} · v{pol.current_version})</span></p>
              </div>
              <button
                type="button"
                onClick={() =>
                  void api.listPolicyVersions(pol.id).then(setVersions).catch((e) => setError(String(e)))
                }
                className="rounded border border-[#E4E4E0] px-2.5 py-1 hover:border-[#1E3A5F]"
              >
                History
              </button>
            </div>
          ))}
        </div>
        {versions.length > 0 && (
          <div className="rounded-[8px] bg-[#F8F7F4] p-3 text-xs space-y-1">
            <p className="font-semibold">Version Snapshots</p>
            {versions.map((v) => (
              <p key={v.id}>v{v.version_number} — {v.change_summary} (by {v.created_by})</p>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
