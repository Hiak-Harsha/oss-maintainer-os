import { useEffect, useState } from 'react';
import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { AnalyticsHistoryPoint, api, ContributorAnalyticsRow, PortfolioOverview } from '../api/client';

export default function AnalyticsPage({
  overview,
  selectedRepoId,
}: {
  overview: PortfolioOverview | null;
  selectedRepoId: number | null;
}) {
  const [history, setHistory] = useState<AnalyticsHistoryPoint[]>([]);
  const [contribRows, setContribRows] = useState<ContributorAnalyticsRow[]>([]);

  useEffect(() => {
    void api.getContributorAnalytics().then(setContribRows).catch(() => setContribRows([]));
  }, []);

  useEffect(() => {
    if (!selectedRepoId) {
      setHistory([]);
      return;
    }
    void api.getRepoHistory(selectedRepoId).then(setHistory).catch(() => setHistory([]));
  }, [selectedRepoId]);

  const trendData = [...history]
    .reverse()
    .map((h) => ({ date: h.captured_at.slice(5, 16).replace('T', ' '), Health: h.project_health_score }));

  return (
    <div className="space-y-6">
      <div className="rounded-[12px] border border-[#E4E4E0] bg-white p-6">
        <h2 className="editorial-heading mb-4 text-lg font-semibold">Repository Health vs Contribution Readiness</h2>
        {!overview || overview.repositories.length === 0 ? (
          <p className="text-sm text-[#52525B]">Register and scan repositories to view real engineering analytics.</p>
        ) : (
          <div className="h-72 w-full">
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

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-[12px] border border-[#E4E4E0] bg-white p-6">
          <h3 className="editorial-heading mb-4 text-base font-semibold">Historical Health Trend</h3>
          {trendData.length === 0 ? (
            <p className="text-xs text-[#52525B]">Snapshots are recorded automatically during each background scheduler cycle.</p>
          ) : (
            <div className="h-56 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={trendData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E4E4E0" />
                  <XAxis dataKey="date" />
                  <YAxis domain={[0, 100]} />
                  <Tooltip />
                  <Line type="monotone" dataKey="Health" stroke="#1E3A5F" strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        <div className="rounded-[12px] border border-[#E4E4E0] bg-white p-6">
          <h3 className="editorial-heading mb-4 text-base font-semibold">Contributor Activity Summary</h3>
          {contribRows.length === 0 ? (
            <p className="text-xs text-[#52525B]">No contributor analytics available yet.</p>
          ) : (
            <div className="overflow-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-[#E4E4E0] text-[#52525B]">
                    <th className="py-2">Login</th>
                    <th className="py-2">Submitted</th>
                    <th className="py-2">Merged</th>
                    <th className="py-2">Merge %</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E4E4E0]">
                  {contribRows.map((c) => (
                    <tr key={c.login}>
                      <td className="py-2 font-medium">@{c.login}</td>
                      <td className="py-2">{c.prs_submitted}</td>
                      <td className="py-2">{c.prs_merged}</td>
                      <td className="py-2">{c.merge_ratio}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
