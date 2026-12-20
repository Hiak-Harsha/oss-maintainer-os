import { useEffect, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  BarChart3,
  Bell,
  BookOpen,
  CheckCircle2,
  Command,
  FileCode2,
  GitPullRequest,
  Play,
  Plus,
  RefreshCw,
  Search,
  ShieldCheck,
  Sparkles,
  Users,
  Workflow,
  X,
} from 'lucide-react';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import {
  api,
  CommandResponse,
  ContributorItem,
  IssueItem,
  NotificationItem,
  OrgCheckpointReport,
  PortfolioOverview,
  PullRequestItem,
  ReadinessAssessment,
  Repository,
  WorkflowExecutionItem,
  WorkflowItem,
} from './api/client';

type Screen =
  | 'overview'
  | 'repositories'
  | 'contributions'
  | 'issues'
  | 'pull_requests'
  | 'governance'
  | 'analytics'
  | 'workflows'
  | 'notifications'
  | 'command_center';

const NAV_ITEMS: Array<{ id: Screen; label: string; icon: typeof Activity }> = [
  { id: 'overview', label: 'Overview', icon: Activity },
  { id: 'repositories', label: 'Repositories', icon: BookOpen },
  { id: 'contributions', label: 'Contributors', icon: Users },
  { id: 'issues', label: 'Issues', icon: AlertTriangle },
  { id: 'pull_requests', label: 'Pull Requests', icon: GitPullRequest },
  { id: 'governance', label: 'Governance', icon: ShieldCheck },
  { id: 'analytics', label: 'Analytics', icon: BarChart3 },
  { id: 'workflows', label: 'Workflows', icon: Workflow },
  { id: 'notifications', label: 'Notifications', icon: Bell },
  { id: 'command_center', label: 'AI Command', icon: Sparkles },
];

export default function App() {
  const [screen, setScreen] = useState<Screen>('overview');
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [paletteQuery, setPaletteQuery] = useState('');
  const [registerModalOpen, setRegisterModalOpen] = useState(false);

  const [overview, setOverview] = useState<PortfolioOverview | null>(null);
  const [repos, setRepos] = useState<Repository[]>([]);
  const [selectedRepoId, setSelectedRepoId] = useState<number | null>(null);
  const [readiness, setReadiness] = useState<ReadinessAssessment | null>(null);
  const [issues, setIssues] = useState<IssueItem[]>([]);
  const [prs, setPrs] = useState<PullRequestItem[]>([]);
  const [contributors, setContributors] = useState<ContributorItem[]>([]);
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [workflows, setWorkflows] = useState<WorkflowItem[]>([]);
  const [executions, setExecutions] = useState<WorkflowExecutionItem[]>([]);
  const [previews, setPreviews] = useState<Array<{ path: string; action: string; content: string }>>([]);
  const [orgReports, setOrgReports] = useState<OrgCheckpointReport[]>([]);
  const [schedulerRunning, setSchedulerRunning] = useState(false);
  const [botFeedback, setBotFeedback] = useState<string | null>(null);
  const [mentorshipModal, setMentorshipModal] = useState<{
    issue_number: number;
    title: string;
    problem_explanation: string;
    relevant_locations: string[];
    suggested_investigation: string[];
    expected_tests: string[];
    acceptance_criteria: string[];
  } | null>(null);

  const [cmdQuery, setCmdQuery] = useState('Which repository needs attention today?');
  const [cmdResult, setCmdResult] = useState<CommandResponse | null>(null);
  const [useLlm, setUseLlm] = useState(false);
  const [openIssuesOnly, setOpenIssuesOnly] = useState(true);
  const [openPrsOnly, setOpenPrsOnly] = useState(true);
  const [filterRepoId, setFilterRepoId] = useState<number | 'all'>('all');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Register repo modal state
  const [newOwner, setNewOwner] = useState('Hiak-Harsha');
  const [newName, setNewName] = useState('');
  const [newLocalPath, setNewLocalPath] = useState('');

  const loadAll = async () => {
    setLoading(true);
    setError(null);
    try {
      const [ov, rp, iss, prList, contribs, notifs, wfs, execs, sched] = await Promise.all([
        api.getOverview(),
        api.listRepos(),
        api.listIssues(),
        api.listPRs(),
        api.listContributors(),
        api.listNotifications(),
        api.listWorkflows(),
        api.listExecutions(),
        api.getSchedulerStatus().catch(() => ({ enabled: false, running: false })),
      ]);
      setSchedulerRunning(sched.running || sched.enabled);
      setOverview(ov);
      setRepos(rp);
      setIssues(iss);
      setPrs(prList);
      setContributors(contribs);
      setNotifications(notifs);
      setWorkflows(wfs);
      setExecutions(execs);
      if (rp.length > 0 && selectedRepoId === null) {
        setSelectedRepoId(rp[0].id);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load maintainer telemetry');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadAll();
  }, []);

  useEffect(() => {
    if (selectedRepoId === null) {
      setReadiness(null);
      return;
    }
    let cancelled = false;
    api
      .getLatestReadiness(selectedRepoId)
      .then((report) => {
        if (!cancelled) setReadiness(report);
      })
      .catch(() => {
        if (!cancelled) setReadiness(null);
      });
    return () => {
      cancelled = true;
    };
  }, [selectedRepoId]);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        setPaletteOpen((v) => !v);
      }
      if (e.key === 'Escape') {
        setPaletteOpen(false);
        setRegisterModalOpen(false);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, []);

  const handleRegisterRepo = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newOwner.trim() || !newName.trim()) return;
    setLoading(true);
    setError(null);
    try {
      const created = await api.registerRepo({
        owner: newOwner.trim(),
        name: newName.trim(),
        local_path: newLocalPath.trim() || undefined,
      });
      setSelectedRepoId(created.id);
      setNewName('');
      setNewLocalPath('');
      setRegisterModalOpen(false);
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to register repository');
    } finally {
      setLoading(false);
    }
  };

  const handleAssessReadiness = async (repoId: number) => {
    setLoading(true);
    setError(null);
    try {
      await api.scanRepo(repoId);
      const report = await api.assessReadiness(repoId);
      setReadiness(report);
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Readiness assessment failed');
    } finally {
      setLoading(false);
    }
  };

  const handlePreviewGovernance = async (repoId: number) => {
    setLoading(true);
    try {
      const res = await api.previewGovernance(repoId);
      setPreviews(res.previews);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to generate governance previews');
    } finally {
      setLoading(false);
    }
  };

  const handleEnforceOrgCheckpoints = async (contributionsOnly: boolean) => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.enforceOrgCheckpoints(contributionsOnly);
      setOrgReports(res.reports);
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Org checkpoint enforcement failed');
    } finally {
      setLoading(false);
    }
  };

  const handleRunCommand = async (q: string) => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.queryCommandCenter(q, useLlm);
      setCmdResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Command Center query failed');
    } finally {
      setLoading(false);
    }
  };

  const runAction = async (fn: () => Promise<unknown>, successMessage?: string) => {
    setLoading(true);
    setError(null);
    try {
      await fn();
      if (successMessage) setBotFeedback(successMessage);
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Action failed');
    } finally {
      setLoading(false);
    }
  };

  const repoNameById = new Map(repos.map((r) => [r.id, r.full_name]));
  const selectedRepo = repos.find((r) => r.id === selectedRepoId) ?? null;
  const filteredIssues = issues.filter(
    (i) =>
      (!openIssuesOnly || i.state === 'open') &&
      (filterRepoId === 'all' || i.repository_id === filterRepoId)
  );
  const filteredPrs = prs.filter(
    (p) =>
      (!openPrsOnly || p.state === 'open') &&
      (filterRepoId === 'all' || p.repository_id === filterRepoId)
  );

  const unreadCount = notifications.filter((n) => !n.is_read).length;

  return (
    <div className="min-h-screen bg-[#F8F7F4] text-[#18181B]">
      {/* Header */}
      <header className="sticky top-0 z-30 border-b border-[#E4E4E0] bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-6 py-4">
          <div className="flex items-center gap-4">
            <div className="flex h-10 w-10 items-center justify-center rounded-[12px] bg-[#1E3A5F] text-white">
              <ShieldCheck className="h-5 w-5" />
            </div>
            <div>
              <h1 className="editorial-heading text-xl font-semibold text-[#18181B]">OSS Maintainer OS</h1>
              <p className="text-xs text-[#52525B]">Repository Governance · Contribution Intelligence · Engineering Analytics</p>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <span
              className={`hidden sm:inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-medium ${
                schedulerRunning ? 'bg-emerald-100 text-emerald-800' : 'bg-[#F1F0EC] text-[#52525B]'
              }`}
            >
              <span className={`h-2 w-2 rounded-full ${schedulerRunning ? 'bg-emerald-600' : 'bg-zinc-400'}`} />
              {schedulerRunning ? 'Daemon Active' : 'Daemon Idle'}
            </span>
            <button
              type="button"
              onClick={() => setPaletteOpen(true)}
              className="flex items-center gap-2 rounded-[12px] border border-[#E4E4E0] bg-[#F8F7F4] px-3.5 py-2 text-sm text-[#52525B] hover:border-[#1E3A5F]"
            >
              <Command className="h-4 w-4" />
              <span>Jump</span>
              <kbd className="rounded bg-white px-1.5 py-0.5 text-xs border border-[#E4E4E0]">Ctrl+K</kbd>
            </button>
            <button
              type="button"
              onClick={() => setRegisterModalOpen(true)}
              className="flex items-center gap-2 rounded-[12px] bg-[#1E3A5F] px-4 py-2 text-sm font-medium text-white hover:bg-[#162C49]"
            >
              <Plus className="h-4 w-4" />
              <span>Register Repo</span>
            </button>
            <button
              type="button"
              onClick={() => void loadAll()}
              aria-label="Refresh telemetry"
              className="rounded-[12px] border border-[#E4E4E0] bg-white p-2 text-[#52525B] hover:text-[#18181B]"
            >
              <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
            </button>
          </div>
        </div>

        {/* Discoverable Horizontal Navigation */}
        <nav className="mx-auto flex max-w-7xl gap-1 overflow-x-auto px-6 pb-3" aria-label="Primary Navigation">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = screen === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => setScreen(item.id)}
                className={`flex items-center gap-2 whitespace-nowrap rounded-[12px] px-3.5 py-2 text-sm font-medium transition ${
                  active
                    ? 'bg-[#1E3A5F] text-white'
                    : 'text-[#52525B] hover:bg-[#F1F0EC] hover:text-[#18181B]'
                }`}
              >
                <Icon className="h-4 w-4" />
                <span>{item.label}</span>
                {item.id === 'notifications' && unreadCount > 0 && (
                  <span className="rounded-full bg-red-600 px-1.5 py-0.5 text-[11px] font-semibold text-white">
                    {unreadCount}
                  </span>
                )}
              </button>
            );
          })}
        </nav>
      </header>

      <main className="mx-auto max-w-7xl px-6 py-8">
        {error && (
          <div className="mb-6 flex items-center justify-between rounded-[12px] border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
            <span>{error}</span>
            <button type="button" onClick={() => setError(null)} className="text-xs underline">
              Dismiss
            </button>
          </div>
        )}
        {botFeedback && (
          <div className="mb-6 flex items-center justify-between rounded-[12px] border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-900">
            <span>{botFeedback}</span>
            <button type="button" onClick={() => setBotFeedback(null)} className="text-xs underline">
              Dismiss
            </button>
          </div>
        )}

        {/* 1. OVERVIEW */}
        {screen === 'overview' && (
          <div className="space-y-8">
            <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
              <StatCard label="Connected Repositories" value={String(overview?.repositories_count ?? repos.length)} />
              <StatCard label="Avg Readiness Score" value={`${overview?.average_readiness_score ?? 0}/100`} />
              <StatCard label="Open Issues / PRs" value={`${overview?.open_issues_total ?? 0} / ${overview?.pending_prs_total ?? 0}`} />
              <StatCard label="Unread Alerts" value={String(overview?.unread_alerts_count ?? unreadCount)} />
            </div>

            <div className="rounded-[12px] border border-[#E4E4E0] bg-white p-6">
              <div className="mb-4 flex items-center justify-between">
                <h2 className="editorial-heading text-lg font-semibold">Portfolio Health & Readiness</h2>
                <button
                  type="button"
                  onClick={() => setScreen('repositories')}
                  className="text-sm font-medium text-[#1E3A5F] hover:underline"
                >
                  Inspect all repositories →
                </button>
              </div>
              {repos.length === 0 ? (
                <EmptyState
                  title="No repositories connected yet"
                  description="Register a GitHub repository or local project path to run an evidence-backed readiness audit."
                  actionLabel="Register Repository"
                  onAction={() => setRegisterModalOpen(true)}
                />
              ) : (
                <div className="divide-y divide-[#E4E4E0]">
                  {(overview?.repositories ?? []).map((r) => (
                    <div
                      key={r.repository_id}
                      onClick={() => {
                        setSelectedRepoId(r.repository_id);
                        setScreen('repositories');
                      }}
                      className="flex cursor-pointer flex-wrap items-center justify-between gap-4 py-4 px-2 rounded-[8px] hover:bg-[#FAF9F6]"
                    >
                      <div>
                        <p className="font-medium text-[#18181B]">{r.full_name}</p>
                        <p className="text-xs text-[#52525B]">
                          Open Issues: {r.issues_open} · Open PRs: {r.prs_open} · PR Merge Rate: {r.pr_merge_rate}%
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
        )}

        {/* 2. REPOSITORIES & READINESS */}
        {screen === 'repositories' && (
          <div className="space-y-6">
            <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
              <div className="rounded-[12px] border border-[#E4E4E0] bg-white p-5 lg:col-span-1">
                <div className="mb-4 flex items-center justify-between gap-2">
                  <h2 className="editorial-heading text-lg font-semibold">Repository Inventory</h2>
                  <button
                    type="button"
                    onClick={() =>
                      void runAction(
                        () => api.importAccountRepos(),
                        'Account repositories imported.'
                      )
                    }
                    className="rounded-[8px] border border-[#E4E4E0] bg-[#F8F7F4] px-2.5 py-1 text-xs font-medium hover:border-[#1E3A5F]"
                  >
                    Import Account
                  </button>
                </div>
                <div className="space-y-3">
                  {repos.map((r) => (
                    <div
                      key={r.id}
                      onClick={() => setSelectedRepoId(r.id)}
                      className={`cursor-pointer rounded-[12px] border p-4 transition ${
                        selectedRepoId === r.id ? 'border-[#1E3A5F] bg-[#F4F6F9]' : 'border-[#E4E4E0] hover:bg-[#FAF9F6]'
                      }`}
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-medium">{r.full_name}</span>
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
                            setSelectedRepoId(r.id);
                            void handleAssessReadiness(r.id);
                          }}
                          className="rounded-[8px] bg-[#1E3A5F] px-2.5 py-1 text-xs text-white"
                        >
                          Audit Readiness
                        </button>
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            void runAction(
                              async () => {
                                await api.deleteRepo(r.id);
                                if (selectedRepoId === r.id) setSelectedRepoId(null);
                              },
                              `Removed ${r.full_name} from active governance.`
                            );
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

              <div className="rounded-[12px] border border-[#E4E4E0] bg-white p-6 lg:col-span-2">
                <h2 className="editorial-heading mb-4 text-lg font-semibold">
                  14-Criterion Contribution Readiness Report
                  {selectedRepo ? ` — ${selectedRepo.full_name}` : ''}
                </h2>
                {!readiness ? (
                  <p className="text-sm text-[#52525B]">Select a repository and click &ldquo;Audit Readiness&rdquo; to generate a measurable report.</p>
                ) : (
                  <div className="space-y-6">
                    <div className="flex flex-wrap items-center justify-between gap-4 rounded-[12px] bg-[#F8F7F4] p-4 border border-[#E4E4E0]">
                      <div>
                        <p className="text-xs uppercase tracking-wider text-[#52525B]">Overall Readiness</p>
                        <p className="editorial-heading text-3xl font-bold text-[#1E3A5F]">{readiness.overall_score}/100</p>
                      </div>
                      <span className="rounded-full bg-[#1E3A5F] px-3 py-1 text-xs font-medium text-white uppercase">
                        {readiness.readiness_tier.replace('_', ' ')}
                      </span>
                    </div>

                    <div className="space-y-2">
                      {readiness.criteria_results.map((c) => (
                        <div key={c.id} className="flex items-start justify-between gap-4 rounded-[10px] border border-[#E4E4E0] p-3 text-sm">
                          <div>
                            <p className="font-medium">
                              <span className="font-mono text-xs text-[#52525B] mr-2">{c.id}</span>
                              {c.name}
                            </p>
                            <p className="text-xs text-[#52525B] mt-0.5">{c.evidence}</p>
                            {c.status !== 'pass' && <p className="text-xs text-[#1E3A5F] mt-1">Fix: {c.remediation}</p>}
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
            </div>
          </div>
        )}

        {/* 3. CONTRIBUTORS */}
        {screen === 'contributions' && (
          <div className="rounded-[12px] border border-[#E4E4E0] bg-white p-6">
            <h2 className="editorial-heading mb-4 text-lg font-semibold">Contributor Directory & Mentorship</h2>
            {contributors.length === 0 ? (
              <p className="text-sm text-[#52525B]">No contributors tracked yet. Sync a repository to discover contributors.</p>
            ) : (
              <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
                {contributors.map((c) => (
                  <div key={c.id} className="rounded-[12px] border border-[#E4E4E0] p-4">
                    <p className="font-medium">@{c.login}</p>
                    <p className="text-xs text-[#52525B]">Level: {c.experience_level} · Onboarding: {c.onboarding_status}</p>
                    <p className="mt-2 text-xs">PRs Submitted: {c.prs_submitted} · Merged: {c.prs_merged}</p>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* 4. ISSUES */}
        {screen === 'issues' && (
          <div className="rounded-[12px] border border-[#E4E4E0] bg-white p-6">
            <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
              <h2 className="editorial-heading text-lg font-semibold">
                Issue Intelligence & Quality Auditor ({filteredIssues.length})
              </h2>
              <div className="flex flex-wrap items-center gap-2">
                <select
                  value={filterRepoId}
                  onChange={(e) => setFilterRepoId(e.target.value === 'all' ? 'all' : Number(e.target.value))}
                  className="rounded-[8px] border border-[#E4E4E0] bg-white px-2.5 py-1.5 text-xs"
                >
                  <option value="all">All Repositories</option>
                  {repos.map((r) => (
                    <option key={r.id} value={r.id}>
                      {r.full_name}
                    </option>
                  ))}
                </select>
                <label className="flex items-center gap-1.5 text-xs text-[#52525B]">
                  <input
                    type="checkbox"
                    checked={openIssuesOnly}
                    onChange={(e) => setOpenIssuesOnly(e.target.checked)}
                  />
                  Open only
                </label>
                {selectedRepoId && (
                  <button
                    type="button"
                    onClick={() =>
                      void runAction(
                        () => api.auditRepoIssues(selectedRepoId),
                        `Audited issues for ${repoNameById.get(selectedRepoId) ?? 'selected repo'}.`
                      )
                    }
                    className="rounded-[10px] bg-[#1E3A5F] px-3.5 py-2 text-xs font-medium text-white"
                  >
                    Audit Selected Repo Issues
                  </button>
                )}
              </div>
            </div>
            {filteredIssues.length === 0 ? (
              <p className="text-sm text-[#52525B]">No matching issues found for the current filter.</p>
            ) : (
              <div className="divide-y divide-[#E4E4E0]">
                {filteredIssues.map((i) => (
                  <div key={i.id} className="py-3.5 flex flex-wrap items-center justify-between gap-4">
                    <div>
                      <p className="font-medium text-sm">
                        <span className="mr-2 rounded bg-[#F4F6F9] px-1.5 py-0.5 text-[11px] font-mono text-[#1E3A5F]">
                          {repoNameById.get(i.repository_id)?.split('/')[1] ?? `repo#${i.repository_id}`}
                        </span>
                        #{i.number} {i.title}
                      </p>
                      <p className="text-xs text-[#52525B] mt-0.5">
                        State: {i.state} · Category: {i.category} · Difficulty: {i.difficulty} · Quality: {i.quality_score}/100
                      </p>
                      {i.recommended_action && <p className="text-xs text-[#1E3A5F] mt-0.5">{i.recommended_action}</p>}
                    </div>
                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        onClick={() =>
                          void api
                            .getIssueMentorship(i.id)
                            .then(setMentorshipModal)
                            .catch((e) => setError(e instanceof Error ? e.message : 'Failed to load mentorship guide'))
                        }
                        className="rounded-[8px] border border-[#E4E4E0] bg-white px-2.5 py-1 text-xs hover:border-[#1E3A5F]"
                      >
                        Mentorship Guide
                      </button>
                      <span className="rounded bg-[#F1F0EC] px-2.5 py-1 text-xs font-medium uppercase">{i.severity}</span>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* 5. PULL REQUESTS */}
        {screen === 'pull_requests' && (
          <div className="rounded-[12px] border border-[#E4E4E0] bg-white p-6">
            <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
              <h2 className="editorial-heading text-lg font-semibold">
                Pull Request Intelligence & Review Queue ({filteredPrs.length})
              </h2>
              <div className="flex flex-wrap items-center gap-2">
                <select
                  value={filterRepoId}
                  onChange={(e) => setFilterRepoId(e.target.value === 'all' ? 'all' : Number(e.target.value))}
                  className="rounded-[8px] border border-[#E4E4E0] bg-white px-2.5 py-1.5 text-xs"
                >
                  <option value="all">All Repositories</option>
                  {repos.map((r) => (
                    <option key={r.id} value={r.id}>
                      {r.full_name}
                    </option>
                  ))}
                </select>
                <label className="flex items-center gap-1.5 text-xs text-[#52525B]">
                  <input
                    type="checkbox"
                    checked={openPrsOnly}
                    onChange={(e) => setOpenPrsOnly(e.target.checked)}
                  />
                  Open only
                </label>
              </div>
            </div>
            {filteredPrs.length === 0 ? (
              <p className="text-sm text-[#52525B]">No matching pull requests found for the current filter.</p>
            ) : (
              <div className="space-y-4">
                {filteredPrs.map((pr) => (
                  <div key={pr.id} className="rounded-[12px] border border-[#E4E4E0] p-4">
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <div>
                        <p className="font-medium">
                          <span className="mr-2 rounded bg-[#F4F6F9] px-1.5 py-0.5 text-[11px] font-mono text-[#1E3A5F]">
                            {repoNameById.get(pr.repository_id)?.split('/')[1] ?? `repo#${pr.repository_id}`}
                          </span>
                          PR #{pr.number}: {pr.title}
                        </p>
                        <p className="text-xs text-[#52525B] mt-0.5">
                          State: {pr.state} · Branch: <span className="font-mono">{pr.head_branch}</span> · CI: {pr.ci_status} · Risk: {pr.risk_score}/100
                        </p>
                      </div>
                      <div className="flex items-center gap-2">
                        <span className="rounded bg-[#F1F0EC] px-2.5 py-1 text-xs font-medium">{pr.readiness_status}</span>
                        <button
                          type="button"
                          onClick={() =>
                            void runAction(() => api.analyzePR(pr.id), `Analyzed PR #${pr.number}.`)
                          }
                          className="rounded-[8px] bg-[#1E3A5F] px-3 py-1.5 text-xs text-white"
                        >
                          Analyze PR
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
          </div>
        )}

        {/* 6. GOVERNANCE */}
        {screen === 'governance' && (
          <div className="space-y-6">
            <div className="rounded-[12px] border border-[#E4E4E0] bg-white p-6 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h2 className="editorial-heading text-lg font-semibold">Organization Checkpoints & Enforcement Gates</h2>
                  <p className="text-xs text-[#52525B]">
                    Enforce 6 org-grade checkpoints across repositories where contributions are active and create approval-gated workflows when blocked.
                  </p>
                </div>
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={() => void handleEnforceOrgCheckpoints(true)}
                    className="rounded-[10px] border border-[#E4E4E0] bg-[#F8F7F4] px-3.5 py-2 text-xs font-medium hover:border-[#1E3A5F]"
                  >
                    Enforce Active-Contribution Repos
                  </button>
                  <button
                    type="button"
                    onClick={() => void handleEnforceOrgCheckpoints(false)}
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
                        <span
                          className={`rounded px-2.5 py-0.5 text-xs font-medium ${
                            rep.org_compliant ? 'bg-emerald-100 text-emerald-800' : 'bg-amber-100 text-amber-800'
                          }`}
                        >
                          {rep.checkpoints_passed}/{rep.checkpoints_total} Checkpoints Passed
                        </span>
                      </div>
                      <div className="mt-3 grid grid-cols-1 gap-2 md:grid-cols-2">
                        {rep.checkpoints.map((cp) => (
                          <div key={cp.id} className="rounded-[8px] border border-[#E4E4E0] bg-[#F8F7F4] p-2.5 text-xs">
                            <div className="flex items-center justify-between font-medium">
                              <span>{cp.name}</span>
                              <span className={cp.passed ? 'text-emerald-700' : 'text-red-700'}>
                                {cp.passed ? 'PASS' : 'BLOCKED'}
                              </span>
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
                  onChange={(e) => setSelectedRepoId(e.target.value ? Number(e.target.value) : null)}
                  className="rounded-[8px] border border-[#E4E4E0] bg-white px-2.5 py-1.5 text-xs"
                >
                  {repos.map((r) => (
                    <option key={r.id} value={r.id}>
                      {r.full_name}
                    </option>
                  ))}
                </select>
                {selectedRepoId && (
                  <>
                    <button
                      type="button"
                      onClick={() => void handlePreviewGovernance(selectedRepoId)}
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
            {previews.length === 0 ? (
              <p className="text-sm text-[#52525B]">
                Click &ldquo;Generate Config Previews&rdquo; to inspect generated CONTRIBUTING.md, SECURITY.md, templates, and CI workflows before applying.
              </p>
            ) : (
              <div className="space-y-4">
                {previews.map((p) => (
                  <div key={p.path} className="rounded-[12px] border border-[#E4E4E0] p-4">
                    <div className="mb-2 flex items-center justify-between">
                      <span className="font-mono text-sm font-medium">{p.path}</span>
                      <span className="rounded bg-[#F1F0EC] px-2 py-0.5 text-xs">{p.action}</span>
                    </div>
                    <pre className="max-h-48 overflow-auto rounded bg-[#F8F7F4] p-3 font-mono text-xs text-[#18181B]">
                      {p.content}
                    </pre>
                  </div>
                ))}
              </div>
            )}
          </div>
          </div>
        )}

        {/* 7. ANALYTICS */}
        {screen === 'analytics' && (
          <div className="rounded-[12px] border border-[#E4E4E0] bg-white p-6">
            <h2 className="editorial-heading mb-4 text-lg font-semibold">Repository Health vs Contribution Readiness</h2>
            {!overview || overview.repositories.length === 0 ? (
              <p className="text-sm text-[#52525B]">Register and scan repositories to view real engineering analytics.</p>
            ) : (
              <div className="h-80 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={overview.repositories.map((r) => ({
                      name: r.full_name.split('/')[1] || r.full_name,
                      Health: r.project_health_score,
                      Readiness: r.health_components.contribution_readiness_score,
                    }))}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#E4E4E0" />
                    <XAxis dataKey="name" />
                    <YAxis domain={[0, 100]} />
                    <Tooltip />
                    <Bar dataKey="Health" fill="#1E3A5F" radius={[6, 6, 0, 0]} />
                    <Bar dataKey="Readiness" fill="#5A8F7B" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>
        )}

        {/* 8. WORKFLOWS */}
        {screen === 'workflows' && (
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <div className="rounded-[12px] border border-[#E4E4E0] bg-white p-6">
              <div className="mb-4 flex items-center justify-between">
                <h2 className="editorial-heading text-lg font-semibold">Configured Workflows</h2>
                <button
                  type="button"
                  onClick={() =>
                    void runAction(
                      () => api.runSchedulerNow(),
                      'Reconciliation daemon cycle completed.'
                    )
                  }
                  className="rounded-[8px] border border-[#E4E4E0] bg-[#F8F7F4] px-3 py-1.5 text-xs font-medium hover:border-[#1E3A5F]"
                >
                  Run Scheduler Now
                </button>
              </div>
              <div className="space-y-3">
                {workflows.map((wf) => (
                  <div key={wf.id} className="rounded-[12px] border border-[#E4E4E0] p-4">
                    <div className="flex items-center justify-between">
                      <p className="font-medium">{wf.name}</p>
                      <button
                        type="button"
                        onClick={() =>
                          void runAction(
                            () => api.triggerWorkflow(wf.id, selectedRepoId ?? undefined),
                            `Triggered workflow: ${wf.name}`
                          )
                        }
                        className="flex items-center gap-1.5 rounded-[8px] bg-[#1E3A5F] px-3 py-1.5 text-xs text-white"
                      >
                        <Play className="h-3.5 w-3.5" />
                        <span>Run</span>
                      </button>
                    </div>
                    <p className="mt-1 text-xs text-[#52525B]">{wf.description}</p>
                  </div>
                ))}
              </div>
            </div>

            <div className="rounded-[12px] border border-[#E4E4E0] bg-white p-6">
              <h2 className="editorial-heading mb-4 text-lg font-semibold">Execution History & Approvals</h2>
              <div className="space-y-3 max-h-[520px] overflow-auto">
                {executions.map((ex) => (
                  <div key={ex.id} className="rounded-[12px] border border-[#E4E4E0] p-4">
                    <div className="flex items-center justify-between">
                      <span className="text-sm font-medium">Execution #{ex.id}</span>
                      <span className="rounded bg-[#F1F0EC] px-2 py-0.5 text-xs uppercase">{ex.status}</span>
                    </div>
                    {ex.status === 'awaiting_approval' && (
                      <button
                        type="button"
                        onClick={() =>
                          void runAction(
                            () => api.approveExecution(ex.id),
                            `Approved and completed execution #${ex.id}.`
                          )
                        }
                        className="mt-3 flex items-center gap-1.5 rounded-[8px] bg-emerald-700 px-3 py-1.5 text-xs text-white"
                      >
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        <span>Approve & Execute</span>
                      </button>
                    )}
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}

        {/* 9. NOTIFICATIONS */}
        {screen === 'notifications' && (
          <div className="rounded-[12px] border border-[#E4E4E0] bg-white p-6">
            <h2 className="editorial-heading mb-4 text-lg font-semibold">Maintainer Alert Inbox</h2>
            {notifications.length === 0 ? (
              <p className="text-sm text-[#52525B]">No notifications recorded.</p>
            ) : (
              <div className="divide-y divide-[#E4E4E0]">
                {notifications.map((n) => (
                  <div key={n.id} className="flex items-center justify-between gap-4 py-3.5">
                    <div>
                      <p className="font-medium text-sm">{n.title}</p>
                      <p className="text-xs text-[#52525B]">{n.context}</p>
                      {n.recommended_action && <p className="text-xs text-[#1E3A5F] mt-0.5">{n.recommended_action}</p>}
                    </div>
                    {!n.is_read && (
                      <button
                        type="button"
                        onClick={() => void api.markNotificationRead(n.id).then(loadAll)}
                        className="rounded-[8px] border border-[#E4E4E0] px-2.5 py-1 text-xs hover:border-[#1E3A5F]"
                      >
                        Mark read
                      </button>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* 10. AI COMMAND CENTER */}
        {screen === 'command_center' && (
          <div className="rounded-[12px] border border-[#E4E4E0] bg-white p-6 space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 className="editorial-heading text-lg font-semibold">Maintainer AI Command Center</h2>
              <label className="flex items-center gap-2 text-xs text-[#52525B]">
                <input
                  type="checkbox"
                  checked={useLlm}
                  onChange={(e) => setUseLlm(e.target.checked)}
                />
                Use local Ollama LLM (slower)
              </label>
            </div>
            <div className="flex flex-wrap gap-2">
              {[
                'Which repository needs attention today?',
                'Which PR should I review first?',
                'Are my repositories ready for GSoC contributors?',
                'Which issues should be labeled good first issue?',
                'What is the biggest engineering risk right now?',
              ].map((preset) => (
                <button
                  key={preset}
                  type="button"
                  onClick={() => {
                    setCmdQuery(preset);
                    void handleRunCommand(preset);
                  }}
                  className="rounded-full border border-[#E4E4E0] bg-[#F8F7F4] px-3 py-1.5 text-xs hover:border-[#1E3A5F]"
                >
                  {preset}
                </button>
              ))}
            </div>
            <div className="flex gap-3">
              <input
                type="text"
                value={cmdQuery}
                onChange={(e) => setCmdQuery(e.target.value)}
                className="flex-1 rounded-[12px] border border-[#E4E4E0] px-4 py-2.5 text-sm focus:border-[#1E3A5F] focus:outline-none"
                placeholder="Ask a question grounded in your synchronized repository telemetry..."
              />
              <button
                type="button"
                onClick={() => void handleRunCommand(cmdQuery)}
                className="rounded-[12px] bg-[#1E3A5F] px-5 py-2.5 text-sm font-medium text-white"
              >
                Ask
              </button>
            </div>
            {cmdResult && (
              <div className="rounded-[12px] border border-[#E4E4E0] bg-[#F8F7F4] p-5 space-y-3">
                <div className="flex items-center justify-between text-xs text-[#52525B]">
                  <span>
                    Provider: <strong>{cmdResult.provider}</strong> ({cmdResult.model_name})
                  </span>
                  <span>Confidence: {Math.round(cmdResult.confidence * 100)}%</span>
                </div>
                <p className="text-sm leading-relaxed text-[#18181B]">{cmdResult.summary}</p>
                {cmdResult.evidence.length > 0 && (
                  <div>
                    <p className="text-xs font-semibold uppercase text-[#52525B]">Evidence</p>
                    <ul className="mt-1 list-disc pl-5 text-xs text-[#52525B]">
                      {cmdResult.evidence.map((ev, idx) => (
                        <li key={idx}>{ev}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            )}
          </div>
        )}
      </main>

      {/* Command Palette Modal (Ctrl+K) */}
      {paletteOpen && (
        <div className="fixed inset-0 z-50 flex items-start justify-center bg-black/30 pt-24 px-4">
          <div className="w-full max-w-lg rounded-[12px] border border-[#E4E4E0] bg-white p-4 shadow-xl">
            <div className="flex items-center gap-2 border-b border-[#E4E4E0] pb-3">
              <Search className="h-4 w-4 text-[#52525B]" />
              <input
                type="text"
                autoFocus
                value={paletteQuery}
                onChange={(e) => setPaletteQuery(e.target.value)}
                placeholder="Jump to screen..."
                className="flex-1 text-sm focus:outline-none"
              />
              <button type="button" onClick={() => setPaletteOpen(false)}>
                <X className="h-4 w-4 text-[#52525B]" />
              </button>
            </div>
            <div className="mt-2 max-h-64 overflow-auto">
              {NAV_ITEMS.filter((n) => n.label.toLowerCase().includes(paletteQuery.toLowerCase())).map((n) => (
                <button
                  key={n.id}
                  type="button"
                  onClick={() => {
                    setScreen(n.id);
                    setPaletteOpen(false);
                    setPaletteQuery('');
                  }}
                  className="flex w-full items-center gap-3 rounded-[8px] px-3 py-2 text-left text-sm hover:bg-[#F8F7F4]"
                >
                  <n.icon className="h-4 w-4 text-[#1E3A5F]" />
                  <span>{n.label}</span>
                </button>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Register Repository Modal */}
      {registerModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/30 px-4">
          <form
            onSubmit={handleRegisterRepo}
            className="w-full max-w-md rounded-[12px] border border-[#E4E4E0] bg-white p-6 shadow-xl space-y-4"
          >
            <div className="flex items-center justify-between">
              <h3 className="editorial-heading text-lg font-semibold">Register GitHub Repository</h3>
              <button type="button" onClick={() => setRegisterModalOpen(false)}>
                <X className="h-4 w-4 text-[#52525B]" />
              </button>
            </div>
            <div>
              <label className="block text-xs font-medium text-[#52525B] mb-1">Owner / Organization</label>
              <input
                type="text"
                required
                value={newOwner}
                onChange={(e) => setNewOwner(e.target.value)}
                className="w-full rounded-[10px] border border-[#E4E4E0] px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-[#52525B] mb-1">Repository Name</label>
              <input
                type="text"
                required
                value={newName}
                onChange={(e) => setNewName(e.target.value)}
                placeholder="e.g. opensource-pulse"
                className="w-full rounded-[10px] border border-[#E4E4E0] px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-[#52525B] mb-1">Local Workspace Path (optional)</label>
              <input
                type="text"
                value={newLocalPath}
                onChange={(e) => setNewLocalPath(e.target.value)}
                placeholder="e.g. C:\Users\madha\opensource-pulse"
                className="w-full rounded-[10px] border border-[#E4E4E0] px-3 py-2 text-sm"
              />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setRegisterModalOpen(false)}
                className="rounded-[10px] border border-[#E4E4E0] px-4 py-2 text-sm"
              >
                Cancel
              </button>
              <button
                type="submit"
                className="rounded-[10px] bg-[#1E3A5F] px-4 py-2 text-sm font-medium text-white"
              >
                Register & Sync
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Mentorship Guide Modal */}
      {mentorshipModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/30 px-4">
          <div className="w-full max-w-lg rounded-[12px] border border-[#E4E4E0] bg-white p-6 shadow-xl space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="editorial-heading text-lg font-semibold">
                Mentorship Guide — #{mentorshipModal.issue_number}
              </h3>
              <button type="button" onClick={() => setMentorshipModal(null)}>
                <X className="h-4 w-4 text-[#52525B]" />
              </button>
            </div>
            <p className="text-sm font-medium">{mentorshipModal.title}</p>
            <p className="text-xs text-[#52525B]">{mentorshipModal.problem_explanation}</p>
            <div>
              <p className="text-xs font-semibold uppercase text-[#52525B]">Suggested Investigation</p>
              <ul className="mt-1 list-disc pl-5 text-xs text-[#18181B]">
                {mentorshipModal.suggested_investigation.map((s, idx) => (
                  <li key={idx}>{s}</li>
                ))}
              </ul>
            </div>
            <div>
              <p className="text-xs font-semibold uppercase text-[#52525B]">Acceptance Criteria</p>
              <ul className="mt-1 list-disc pl-5 text-xs text-[#18181B]">
                {mentorshipModal.acceptance_criteria.map((a, idx) => (
                  <li key={idx}>{a}</li>
                ))}
              </ul>
            </div>
          </div>
        </div>
      )}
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

function EmptyState({
  title,
  description,
  actionLabel,
  onAction,
}: {
  title: string;
  description: string;
  actionLabel: string;
  onAction: () => void;
}) {
  return (
    <div className="rounded-[12px] border border-dashed border-[#E4E4E0] p-8 text-center">
      <p className="font-medium text-[#18181B]">{title}</p>
      <p className="mt-1 text-sm text-[#52525B]">{description}</p>
      <button
        type="button"
        onClick={onAction}
        className="mt-4 rounded-[10px] bg-[#1E3A5F] px-4 py-2 text-sm font-medium text-white"
      >
        {actionLabel}
      </button>
    </div>
  );
}
