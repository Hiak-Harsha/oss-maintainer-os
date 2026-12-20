import { useEffect, useState } from 'react';
import { api, AuditEventItem, GitHubConnection } from '../api/client';

export default function SettingsPage({
  runAction,
}: {
  runAction: (fn: () => Promise<unknown>, successMessage?: string) => Promise<void>;
}) {
  const [connections, setConnections] = useState<GitHubConnection[]>([]);
  const [auditEvents, setAuditEvents] = useState<AuditEventItem[]>([]);
  const [pulse, setPulse] = useState<{ available: boolean; error?: string } | null>(null);
  const [auditFilter, setAuditFilter] = useState('');

  const [login, setLogin] = useState('Hiak-Harsha');
  const [token, setToken] = useState('');
  const [perm, setPerm] = useState('observe');

  const refresh = () => {
    void api.listConnections().then(setConnections).catch(() => setConnections([]));
    void api.listAuditEvents(50).then(setAuditEvents).catch(() => setAuditEvents([]));
    void api.getPulseSignals().then((p) => setPulse(p)).catch(() => setPulse({ available: false, error: 'Unreachable' }));
  };

  useEffect(() => {
    refresh();
  }, []);

  const handleAddConn = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!login.trim() || !token.trim()) return;
    await runAction(async () => {
      await api.createConnection({
        account_login: login.trim(),
        account_type: 'user',
        auth_mode: 'pat',
        token: token.trim(),
        permission_level: perm,
      });
      setToken('');
      refresh();
    }, `Stored encrypted GitHub connection for ${login.trim()}.`);
  };

  const filteredEvents = auditEvents.filter((ev) =>
    `${ev.action_name} ${ev.target_id} ${ev.actor}`.toLowerCase().includes(auditFilter.toLowerCase())
  );

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-[12px] border border-[#E4E4E0] bg-white p-6 space-y-4">
          <h2 className="editorial-heading text-lg font-semibold">GitHub Connections (Encrypted Vault)</h2>
          <form onSubmit={handleAddConn} className="space-y-3">
            <input
              type="text"
              required
              value={login}
              onChange={(e) => setLogin(e.target.value)}
              placeholder="GitHub login"
              className="w-full rounded-[8px] border border-[#E4E4E0] px-3 py-1.5 text-sm"
            />
            <input
              type="password"
              required
              value={token}
              onChange={(e) => setToken(e.target.value)}
              placeholder="GitHub PAT or App installation token"
              className="w-full rounded-[8px] border border-[#E4E4E0] px-3 py-1.5 text-sm"
            />
            <div className="flex gap-2">
              <select value={perm} onChange={(e) => setPerm(e.target.value)} className="rounded-[8px] border border-[#E4E4E0] bg-white px-3 py-1.5 text-sm">
                <option value="observe">Observe (read-only)</option>
                <option value="recommend">Recommend</option>
                <option value="prepare">Prepare</option>
                <option value="execute">Execute (approved bot)</option>
              </select>
              <button type="submit" className="rounded-[8px] bg-[#1E3A5F] px-4 py-1.5 text-sm font-medium text-white">
                Save Connection
              </button>
            </div>
          </form>
          <div className="divide-y divide-[#E4E4E0] text-xs">
            {connections.map((c) => (
              <div key={c.id} className="flex items-center justify-between py-2">
                <span className="font-medium">{c.account_login} ({c.auth_mode})</span>
                <span className="rounded bg-[#F1F0EC] px-2 py-0.5 uppercase">{c.permission_level}</span>
              </div>
            ))}
          </div>
        </div>

        <div className="rounded-[12px] border border-[#E4E4E0] bg-white p-6 space-y-3">
          <h2 className="editorial-heading text-lg font-semibold">Ecosystem Integration Status</h2>
          <div className="rounded-[10px] border border-[#E4E4E0] bg-[#F8F7F4] p-4 text-sm">
            <p className="font-medium">OpenSource Pulse (`oss-community-sentinel`)</p>
            <p className="mt-1 text-xs text-[#52525B]">
              Status:{' '}
              <strong className={pulse?.available ? 'text-emerald-700' : 'text-amber-700'}>
                {pulse?.available ? 'Connected' : `Unavailable (${pulse?.error ?? 'offline'})`}
              </strong>
            </p>
          </div>
          <p className="text-xs text-[#52525B]">
            Downstream APIs active for <strong>gsoc-navigator-os</strong>: <code>/api/v1/ecosystem/readiness</code>,{' '}
            <code>/api/v1/ecosystem/issues</code>, <code>/api/v1/ecosystem/health</code>.
          </p>
        </div>
      </div>

      <div className="rounded-[12px] border border-[#E4E4E0] bg-white p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="editorial-heading text-lg font-semibold">Audit Events Log ({filteredEvents.length})</h2>
          <input
            type="text"
            value={auditFilter}
            onChange={(e) => setAuditFilter(e.target.value)}
            placeholder="Filter by action or target..."
            className="rounded-[8px] border border-[#E4E4E0] px-3 py-1.5 text-xs"
          />
        </div>
        <div className="max-h-72 overflow-auto divide-y divide-[#E4E4E0] text-xs">
          {filteredEvents.map((ev) => (
            <div key={ev.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
              <div>
                <span className="font-mono font-medium">{ev.action_name}</span> → <span>{ev.target_id}</span>
                <span className="ml-2 text-[#52525B]">({ev.actor})</span>
              </div>
              <span className="rounded bg-[#F1F0EC] px-2 py-0.5 uppercase">{ev.action_level}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
