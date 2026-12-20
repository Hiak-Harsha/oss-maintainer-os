import { useState } from 'react';
import { CheckCircle2, Play } from 'lucide-react';
import { api, WorkflowExecutionItem, WorkflowItem } from '../api/client';

export default function WorkflowsPage({
  workflows,
  executions,
  selectedRepoId,
  runAction,
}: {
  workflows: WorkflowItem[];
  executions: WorkflowExecutionItem[];
  selectedRepoId: number | null;
  runAction: (fn: () => Promise<unknown>, successMessage?: string) => Promise<void>;
}) {
  const [name, setName] = useState('');
  const [trigger, setTrigger] = useState('manual');
  const [desc, setDesc] = useState('');

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;
    await runAction(async () => {
      await api.createWorkflow({
        name: name.trim(),
        trigger_type: trigger,
        description: desc.trim(),
        requires_approval: true,
        steps: [
          { step: 'audit', action: 'evaluate_readiness' },
          { step: 'approval', action: 'human_approval_checkpoint' },
        ],
      });
      setName('');
      setDesc('');
    }, `Created custom workflow '${name.trim()}'.`);
  };

  return (
    <div className="space-y-6">
      <form onSubmit={handleCreate} className="flex flex-wrap items-end gap-3 rounded-[12px] border border-[#E4E4E0] bg-white p-5">
        <input
          type="text"
          required
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="New workflow name"
          className="min-w-[200px] flex-1 rounded-[8px] border border-[#E4E4E0] px-3 py-1.5 text-sm"
        />
        <select value={trigger} onChange={(e) => setTrigger(e.target.value)} className="rounded-[8px] border border-[#E4E4E0] bg-white px-3 py-1.5 text-sm">
          <option value="manual">Manual</option>
          <option value="pull_request.opened">PR Opened</option>
          <option value="issues.opened">Issue Opened</option>
        </select>
        <input
          type="text"
          value={desc}
          onChange={(e) => setDesc(e.target.value)}
          placeholder="Short description"
          className="min-w-[220px] flex-1 rounded-[8px] border border-[#E4E4E0] px-3 py-1.5 text-sm"
        />
        <button type="submit" className="rounded-[8px] bg-[#1E3A5F] px-4 py-1.5 text-sm font-medium text-white">
          Create Workflow
        </button>
      </form>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-[12px] border border-[#E4E4E0] bg-white p-6">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="editorial-heading text-lg font-semibold">Configured Workflows</h2>
            <button
              type="button"
              onClick={() => void runAction(() => api.runSchedulerNow(), 'Reconciliation daemon cycle completed.')}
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
          <div className="max-h-[520px] space-y-3 overflow-auto">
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
                      void runAction(() => api.approveExecution(ex.id), `Approved and completed execution #${ex.id}.`)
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
    </div>
  );
}
