import { useEffect, useState } from 'react';
import { AgentSpec, api, CommandResponse } from '../api/client';

export default function CommandCenterPage({
  setError,
}: {
  setError: (msg: string | null) => void;
}) {
  const [query, setQuery] = useState('Which repository needs attention today?');
  const [useLlm, setUseLlm] = useState(false);
  const [result, setResult] = useState<CommandResponse | null>(null);
  const [agents, setAgents] = useState<AgentSpec[]>([]);
  const [selectedAgent, setSelectedAgent] = useState('command_center');
  const [running, setRunning] = useState(false);

  useEffect(() => {
    void api.listAgents().then(setAgents).catch(() => setAgents([]));
  }, []);

  const run = async (q: string, agent = selectedAgent) => {
    setRunning(true);
    setError(null);
    try {
      const res =
        agent === 'command_center'
          ? await api.queryCommandCenter(q, useLlm)
          : await api.runAgent(agent, q, useLlm);
      setResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Agent execution failed');
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="space-y-6 rounded-[12px] border border-[#E4E4E0] bg-white p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="editorial-heading text-lg font-semibold">Maintainer AI Command Center</h2>
        <div className="flex items-center gap-3">
          <select
            value={selectedAgent}
            onChange={(e) => setSelectedAgent(e.target.value)}
            className="rounded-[8px] border border-[#E4E4E0] bg-white px-2.5 py-1.5 text-xs"
          >
            <option value="command_center">Command Center (Auto)</option>
            {agents.map((a) => (
              <option key={a.name} value={a.name}>{a.name} ({a.max_permission})</option>
            ))}
          </select>
          <label className="flex items-center gap-1.5 text-xs text-[#52525B]">
            <input type="checkbox" checked={useLlm} onChange={(e) => setUseLlm(e.target.checked)} />
            Use local Ollama LLM
          </label>
        </div>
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
              setQuery(preset);
              void run(preset);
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
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          className="flex-1 rounded-[12px] border border-[#E4E4E0] px-4 py-2.5 text-sm focus:border-[#1E3A5F] focus:outline-none"
          placeholder="Ask a question grounded in your synchronized repository telemetry..."
        />
        <button
          type="button"
          disabled={running}
          onClick={() => void run(query)}
          className="rounded-[12px] bg-[#1E3A5F] px-5 py-2.5 text-sm font-medium text-white disabled:opacity-60"
        >
          {running ? 'Running…' : 'Ask'}
        </button>
      </div>

      {result && (
        <div className="space-y-3 rounded-[12px] border border-[#E4E4E0] bg-[#F8F7F4] p-5">
          <div className="flex items-center justify-between text-xs text-[#52525B]">
            <span>
              Agent: <strong>{result.agent_name}</strong> · Provider: <strong>{result.provider}</strong> ({result.model_name})
            </span>
            <span>Confidence: {Math.round(result.confidence * 100)}%</span>
          </div>
          <p className="text-sm leading-relaxed text-[#18181B]">{result.summary}</p>
          {result.evidence.length > 0 && (
            <div>
              <p className="text-xs font-semibold uppercase text-[#52525B]">Evidence</p>
              <ul className="mt-1 list-disc pl-5 text-xs text-[#52525B]">
                {result.evidence.map((ev, idx) => <li key={idx}>{ev}</li>)}
              </ul>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
