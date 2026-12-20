const API_BASE = '/api/v1';

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...(init?.headers || {}) },
    ...init,
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `Request failed with ${res.status}`);
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

export interface Repository {
  id: number;
  owner: string;
  name: string;
  full_name: string;
  html_url: string;
  local_path: string | null;
  description: string | null;
  primary_language: string | null;
  default_branch: string;
  category: string;
  project_group: string;
  stars_count: number;
  open_issues_count: number;
  license_spdx: string | null;
  last_synced_at: string | null;
}

export interface ReadinessAssessment {
  id: number;
  repository_id: number;
  overall_score: number;
  readiness_tier: string;
  category_scores: Record<string, number>;
  criteria_results: Array<{
    id: string;
    name: string;
    category: string;
    score: number;
    weight: number;
    status: string;
    severity: string;
    confidence: number;
    evidence: string;
    remediation: string;
  }>;
  critical_blockers: string[];
  remediation_plan: Array<{ order: number; criterion_id: string; title: string; severity: string; action: string }>;
}

export interface IssueItem {
  id: number;
  repository_id: number;
  number: number;
  title: string;
  state: string;
  category: string;
  priority: string;
  severity: string;
  difficulty: string;
  quality_score: number;
  missing_information: string[];
  recommended_action: string | null;
  is_good_first_issue: boolean;
  html_url: string;
}

export interface PullRequestItem {
  id: number;
  repository_id: number;
  number: number;
  title: string;
  state: string;
  author_login: string | null;
  head_branch: string;
  ci_status: string;
  readiness_status: string;
  risk_score: number;
  deterministic_findings: Array<{ type: string; file: string | null; severity: string; problem: string; suggestion: string }>;
  ai_suggestions: Array<{ type: string; severity: string; problem: string; suggestion: string }>;
  html_url: string;
}

export interface ContributorItem {
  id: number;
  login: string;
  display_name: string | null;
  experience_level: string;
  interests: string[];
  prs_submitted: number;
  prs_merged: number;
  onboarding_status: string;
}

export interface NotificationItem {
  id: number;
  event_type: string;
  severity: string;
  title: string;
  context: string;
  recommended_action: string;
  is_read: boolean;
  created_at: string;
}

export interface WorkflowItem {
  id: number;
  name: string;
  trigger_type: string;
  description: string;
  requires_approval: boolean;
}

export interface WorkflowExecutionItem {
  id: number;
  workflow_id: number;
  status: string;
  approved_by: string | null;
  execution_logs: Array<{ timestamp: string; step: string; status: string }>;
}

export interface PortfolioOverview {
  repositories_count: number;
  average_health_score: number;
  average_readiness_score: number;
  open_issues_total: number;
  pending_prs_total: number;
  unread_alerts_count: number;
  contributors_count: number;
  repositories: Array<{
    repository_id: number;
    full_name: string;
    project_health_score: number;
    pr_merge_rate: number;
    issues_open: number;
    prs_open: number;
    health_components: {
      engineering_scan_score: number;
      contribution_readiness_score: number;
      ci_reliability_score: number;
    };
  }>;
}

export interface CommandResponse {
  agent_name: string;
  provider: string;
  model_name: string;
  summary: string;
  recommendations: string[];
  evidence: string[];
  confidence: number;
}

export interface OrgCheckpointReport {
  repository_id: number;
  full_name: string;
  has_active_contributions: boolean;
  checkpoints_passed: number;
  checkpoints_total: number;
  org_compliant: boolean;
  compliance_rate: number;
  approval_execution_id: number | null;
  checkpoints: Array<{
    id: string;
    name: string;
    passed: boolean;
    evidence: string;
    remediation: string;
  }>;
}

export const api = {
  getOverview: () => request<PortfolioOverview>('/analytics/overview'),
  listRepos: () => request<Repository[]>('/repositories'),
  importAccountRepos: () => request<{ imported_count: number; repositories: string[] }>('/registry/import-account', { method: 'POST' }),
  enforceOrgCheckpoints: (contributionsOnly = false) =>
    request<{ total_evaluated: number; org_compliant_count: number; non_compliant_count: number; reports: OrgCheckpointReport[] }>(
      `/organizations/enforce-checkpoints?contributions_only=${contributionsOnly}`,
      { method: 'POST' }
    ),
  registerRepo: (payload: { owner: string; name: string; local_path?: string; category?: string }) =>
    request<Repository>('/repositories', { method: 'POST', body: JSON.stringify(payload) }),
  syncRepo: (id: number) => request(`/repositories/${id}/sync`, { method: 'POST' }),
  scanRepo: (id: number) => request(`/repositories/${id}/scan`, { method: 'POST' }),
  assessReadiness: (id: number) => request<ReadinessAssessment>(`/repositories/${id}/readiness`, { method: 'POST' }),
  getLatestReadiness: (id: number) => request<ReadinessAssessment>(`/repositories/${id}/readiness/latest`),
  listIssues: () => request<IssueItem[]>('/issues'),
  auditRepoIssues: (id: number) => request<IssueItem[]>(`/repositories/${id}/issues/audit`, { method: 'POST' }),
  listPRs: () => request<PullRequestItem[]>('/pull-requests'),
  analyzePR: (id: number) => request<PullRequestItem>(`/pull-requests/${id}/analyze`, { method: 'POST' }),
  listContributors: () => request<ContributorItem[]>('/contributors'),
  createContributor: (payload: { login: string; experience_level: string; skills: string[] }) =>
    request<ContributorItem>('/contributors', { method: 'POST', body: JSON.stringify(payload) }),
  listPolicies: () => request<Array<{ id: number; name: string; scope: string; current_version: number; rules: Record<string, unknown> }>>('/policies'),
  previewGovernance: (repoId: number) =>
    request<{ previews: Array<{ path: string; action: string; content: string }> }>(`/repositories/${repoId}/governance/preview`, {
      method: 'POST',
      body: JSON.stringify({}),
    }),
  listNotifications: () => request<NotificationItem[]>('/notifications'),
  markNotificationRead: (id: number) => request<NotificationItem>(`/notifications/${id}/read`, { method: 'POST' }),
  listWorkflows: () => request<WorkflowItem[]>('/workflows'),
  listExecutions: () => request<WorkflowExecutionItem[]>('/workflow-executions'),
  triggerWorkflow: (id: number, repositoryId?: number) =>
    request<WorkflowExecutionItem>(`/workflows/${id}/trigger`, {
      method: 'POST',
      body: JSON.stringify({ repository_id: repositoryId ?? null }),
    }),
  approveExecution: (id: number) =>
    request<WorkflowExecutionItem>(`/workflow-executions/${id}/approve`, {
      method: 'POST',
      body: JSON.stringify({ approved: true }),
    }),
  getSchedulerStatus: () =>
    request<{ enabled: boolean; running: boolean; interval_seconds: number; runs_count: number; last_run_at: string | null }>('/scheduler/status'),
  runSchedulerNow: () => request<{ repositories_processed: number; regressions_detected: number }>('/scheduler/run-now', { method: 'POST' }),
  applyGovernancePR: (repoId: number) =>
    request<{ status: string; pr_url: string | null; files_committed: string[] }>(`/repositories/${repoId}/governance/apply-pr`, {
      method: 'POST',
      body: JSON.stringify({ approved: true }),
    }),
  protectBranch: (repoId: number) =>
    request<{ status: string; branch: string }>(`/repositories/${repoId}/governance/protect-branch`, {
      method: 'POST',
      body: JSON.stringify({ approved: true }),
    }),
  deleteRepo: (repoId: number) =>
    request<void>(`/repositories/${repoId}`, { method: 'DELETE' }),
  postPRComment: (prId: number) =>
    request<{ status: string; comment_url: string | null }>(`/pull-requests/${prId}/post-comment`, {
      method: 'POST',
      body: JSON.stringify({ approved: true }),
    }),
  getIssueMentorship: (issueId: number) =>
    request<{
      issue_number: number;
      title: string;
      problem_explanation: string;
      relevant_locations: string[];
      suggested_investigation: string[];
      expected_tests: string[];
      acceptance_criteria: string[];
    }>(`/issues/${issueId}/mentorship`),
  queryCommandCenter: (query: string, useLlm = false) =>
    request<CommandResponse>('/command-center/query', {
      method: 'POST',
      body: JSON.stringify({ query, use_llm: useLlm }),
    }),
};
