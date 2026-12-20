import { lazy, Suspense, useEffect, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  BarChart3,
  Bell,
  BookOpen,
  Command,
  GitPullRequest,
  Plus,
  RefreshCw,
  Search,
  Settings,
  ShieldCheck,
  Sparkles,
  Users,
  Workflow,
  X,
} from 'lucide-react';
import {
  api,
  ContributorItem,
  IssueItem,
  NotificationItem,
  PortfolioOverview,
  PullRequestItem,
  ReadinessAssessment,
  Repository,
  WorkflowExecutionItem,
  WorkflowItem,
} from './api/client';

const OverviewPage = lazy(() => import('./pages/OverviewPage'));
const RepositoriesPage = lazy(() => import('./pages/RepositoriesPage'));
const ContributionsPage = lazy(() => import('./pages/ContributionsPage'));
const IssuesPage = lazy(() => import('./pages/IssuesPage'));
const PullRequestsPage = lazy(() => import('./pages/PullRequestsPage'));
const GovernancePage = lazy(() => import('./pages/GovernancePage'));
const AnalyticsPage = lazy(() => import('./pages/AnalyticsPage'));
const WorkflowsPage = lazy(() => import('./pages/WorkflowsPage'));
const NotificationsPage = lazy(() => import('./pages/NotificationsPage'));
const CommandCenterPage = lazy(() => import('./pages/CommandCenterPage'));
const SettingsPage = lazy(() => import('./pages/SettingsPage'));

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
  | 'command_center'
  | 'settings';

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
  { id: 'settings', label: 'Settings', icon: Settings },
];

function readInitialScreen(): Screen {
  const hash = window.location.hash.replace('#/', '').trim() as Screen;
  return NAV_ITEMS.some((i) => i.id === hash) ? hash : 'overview';
}

export default function App() {
  const [screen, setScreen] = useState<Screen>(readInitialScreen);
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
  const [schedulerRunning, setSchedulerRunning] = useState(false);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [botFeedback, setBotFeedback] = useState<string | null>(null);

  const [newOwner, setNewOwner] = useState('Hiak-Harsha');
  const [newName, setNewName] = useState('');
  const [newLocalPath, setNewLocalPath] = useState('');

  const navigate = (next: Screen) => {
    setScreen(next);
    window.location.hash = `#/${next}`;
  };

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
    const onHash = () => setScreen(readInitialScreen());
    window.addEventListener('hashchange', onHash);
    return () => window.removeEventListener('hashchange', onHash);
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

  const handleAssessReadiness = async (repoId: number) => {
    await runAction(async () => {
      await api.scanRepo(repoId);
      const report = await api.assessReadiness(repoId);
      setReadiness(report);
    }, 'Scan and 14-criterion readiness audit completed.');
  };

  const handleRegisterRepo = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newOwner.trim() || !newName.trim()) return;
    await runAction(async () => {
      const created = await api.registerRepo({
        owner: newOwner.trim(),
        name: newName.trim(),
        local_path: newLocalPath.trim() || undefined,
      });
      setSelectedRepoId(created.id);
      setNewName('');
      setNewLocalPath('');
      setRegisterModalOpen(false);
    }, `Registered ${newOwner.trim()}/${newName.trim()}.`);
  };

  const unreadCount = notifications.filter((n) => !n.is_read).length;

  return (
    <div className="min-h-screen bg-[#F8F7F4] text-[#18181B]">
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
              className={`hidden items-center gap-1.5 rounded-full px-3 py-1 text-xs font-medium sm:inline-flex ${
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
              <kbd className="rounded border border-[#E4E4E0] bg-white px-1.5 py-0.5 text-xs">Ctrl+K</kbd>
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

        <nav className="mx-auto flex max-w-7xl gap-1 overflow-x-auto px-6 pb-3" aria-label="Primary Navigation">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = screen === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => navigate(item.id)}
                className={`flex items-center gap-2 whitespace-nowrap rounded-[12px] px-3.5 py-2 text-sm font-medium transition ${
                  active ? 'bg-[#1E3A5F] text-white' : 'text-[#52525B] hover:bg-[#F1F0EC] hover:text-[#18181B]'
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
            <button type="button" onClick={() => setError(null)} className="text-xs underline">Dismiss</button>
          </div>
        )}
        {botFeedback && (
          <div className="mb-6 flex items-center justify-between rounded-[12px] border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-900">
            <span>{botFeedback}</span>
            <button type="button" onClick={() => setBotFeedback(null)} className="text-xs underline">Dismiss</button>
          </div>
        )}

        <Suspense fallback={<div className="p-8 text-center text-sm text-[#52525B]">Loading module…</div>}>
          {screen === 'overview' && (
            <OverviewPage
              overview={overview}
              reposCount={repos.length}
              unreadCount={unreadCount}
              onOpenRepo={(id) => {
                setSelectedRepoId(id);
                navigate('repositories');
              }}
              onGoRepositories={() => navigate('repositories')}
              onRegisterRepo={() => setRegisterModalOpen(true)}
            />
          )}
          {screen === 'repositories' && (
            <RepositoriesPage
              repos={repos}
              selectedRepoId={selectedRepoId}
              onSelectRepo={setSelectedRepoId}
              readiness={readiness}
              onAssessReadiness={handleAssessReadiness}
              runAction={runAction}
            />
          )}
          {screen === 'contributions' && (
            <ContributionsPage
              contributors={contributors}
              repos={repos}
              selectedRepoId={selectedRepoId}
              runAction={runAction}
              setError={setError}
            />
          )}
          {screen === 'issues' && (
            <IssuesPage
              issues={issues}
              repos={repos}
              selectedRepoId={selectedRepoId}
              runAction={runAction}
              setError={setError}
            />
          )}
          {screen === 'pull_requests' && (
            <PullRequestsPage
              prs={prs}
              repos={repos}
              runAction={runAction}
              setBotFeedback={setBotFeedback}
              setError={setError}
            />
          )}
          {screen === 'governance' && (
            <GovernancePage
              repos={repos}
              selectedRepoId={selectedRepoId}
              onSelectRepo={setSelectedRepoId}
              runAction={runAction}
              setBotFeedback={setBotFeedback}
              setError={setError}
            />
          )}
          {screen === 'analytics' && <AnalyticsPage overview={overview} selectedRepoId={selectedRepoId} />}
          {screen === 'workflows' && (
            <WorkflowsPage
              workflows={workflows}
              executions={executions}
              selectedRepoId={selectedRepoId}
              runAction={runAction}
            />
          )}
          {screen === 'notifications' && <NotificationsPage notifications={notifications} runAction={runAction} />}
          {screen === 'command_center' && <CommandCenterPage setError={setError} />}
          {screen === 'settings' && <SettingsPage runAction={runAction} />}
        </Suspense>
      </main>

      {paletteOpen && (
        <div className="fixed inset-0 z-50 flex items-start justify-center bg-black/30 px-4 pt-24">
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
              <button type="button" onClick={() => setPaletteOpen(false)}><X className="h-4 w-4 text-[#52525B]" /></button>
            </div>
            <div className="mt-2 max-h-64 overflow-auto">
              {NAV_ITEMS.filter((n) => n.label.toLowerCase().includes(paletteQuery.toLowerCase())).map((n) => (
                <button
                  key={n.id}
                  type="button"
                  onClick={() => {
                    navigate(n.id);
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

      {registerModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/30 px-4">
          <form onSubmit={handleRegisterRepo} className="w-full max-w-md space-y-4 rounded-[12px] border border-[#E4E4E0] bg-white p-6 shadow-xl">
            <div className="flex items-center justify-between">
              <h3 className="editorial-heading text-lg font-semibold">Register GitHub Repository</h3>
              <button type="button" onClick={() => setRegisterModalOpen(false)}><X className="h-4 w-4 text-[#52525B]" /></button>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-[#52525B]">Owner / Organization</label>
              <input type="text" required value={newOwner} onChange={(e) => setNewOwner(e.target.value)} className="w-full rounded-[10px] border border-[#E4E4E0] px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-[#52525B]">Repository Name</label>
              <input type="text" required value={newName} onChange={(e) => setNewName(e.target.value)} placeholder="e.g. opensource-pulse" className="w-full rounded-[10px] border border-[#E4E4E0] px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-[#52525B]">Local Workspace Path (optional)</label>
              <input type="text" value={newLocalPath} onChange={(e) => setNewLocalPath(e.target.value)} placeholder="e.g. C:\Users\madha\opensource-pulse" className="w-full rounded-[10px] border border-[#E4E4E0] px-3 py-2 text-sm" />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setRegisterModalOpen(false)} className="rounded-[10px] border border-[#E4E4E0] px-4 py-2 text-sm">Cancel</button>
              <button type="submit" className="rounded-[10px] bg-[#1E3A5F] px-4 py-2 text-sm font-medium text-white">Register & Sync</button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
