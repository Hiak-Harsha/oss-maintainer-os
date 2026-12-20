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

export interface RepositoryScan {
  id: number;
  repository_id: number;
  scan_source: string;
  detected_stacks: string[];
  quality_metrics: {
    total_files_indexed?: number;
    has_tests?: boolean;
    has_linter?: boolean;
    has_typecheck?: boolean;
    ast_analysis?: {
      python_files_analyzed: number;
      total_functions: number;
      complex_functions_count: number;
      long_functions_count: number;
      bare_excepts_count: number;
      missing_public_docstrings: number;
      unsafe_calls: Array<{ file: string; line: number; call: string }>;
    };
  };
  health_score: number;
  created_at: string;
}

export interface SecurityFinding {
  id: number;
  repository_id: number;
  source: string;
  severity: string;
  title: string;
  description: string;
  file_path: string | null;
  line_number: number | null;
  remediation: string | null;
  status: string;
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

export interface GoodFirstIssueDraft {
  title: string;
  labels: string[];
  difficulty: string;
  rationale: string;
  acceptance_criteria: string[];
}

export interface IssueImprovement {
  issue_id: number;
  number: number;
  quality_score: number;
  missing_information: string[];
  suggested_template: string;
}

export interface IssueMentorship {
  issue_number: number;
  title: string;
  problem_explanation: string;
  relevant_locations: string[];
  suggested_investigation: string[];
  expected_tests: string[];
  acceptance_criteria: string[];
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

export interface PRReviewItem {
  id: number;
  pull_request_id: number;
  reviewer_login: string;
  review_state: string;
  summary: string;
  checklist_results: Record<string, boolean>;
  created_at: string;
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

export interface ContributorAnalyticsRow {
  login: string;
  experience_level: string;
  prs_submitted: number;
  prs_merged: number;
  merge_ratio: number;
  reviews_participated: number;
  issues_resolved: number;
  onboarding_status: string;
}

export interface PolicyItem {
  id: number;
  name: string;
  scope: string;
  repository_id: number | null;
  current_version: number;
  rules: Record<string, unknown>;
}

export interface PolicyVersionItem {
  id: number;
  policy_id: number;
  version_number: number;
  change_summary: string;
  created_by: string;
  created_at: string;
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
  repository_id: number | null;
  status: string;
  approved_by: string | null;
  execution_logs: Array<{ timestamp: string; step: string; status: string }>;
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
    ci_failure_rate?: number;
    avg_merge_hours?: number | null;
    issues_open: number;
    prs_open: number;
    health_components: {
      engineering_scan_score: number;
      contribution_readiness_score: number;
      ci_reliability_score: number;
    };
  }>;
}

export interface AnalyticsHistoryPoint {
  id: number;
  project_health_score: number;
  captured_at: string;
  metrics: Record<string, unknown>;
}

export interface AgentSpec {
  name: string;
  responsibility: string;
  max_permission: string;
  allowed_tools: string[];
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

export interface GitHubConnection {
  id: number;
  account_login: string;
  account_type: string;
  auth_mode: string;
  scopes: string[];
  permission_level: string;
  is_active: boolean;
  created_at: string;
}

export interface AuditEventItem {
  id: number;
  actor: string;
  action_level: string;
  action_name: string;
  target_type: string;
  target_id: string;
  approved: boolean;
  created_at: string;
}

export const api = {
  getOverview: () => request<PortfolioOverview>('/analytics/overview'),
  getRepoHistory: (repoId: number) => request<AnalyticsHistoryPoint[]>(`/analytics/repositories/${repoId}/history`),
  getContributorAnalytics: () => request<ContributorAnalyticsRow[]>('/analytics/contributors'),
  listRepos: () => request<Repository[]>('/repositories'),
  registerRepo: (payload: { owner: string; name: string; local_path?: string; category?: string }) =>
    request<Repository>('/repositories', { method: 'POST', body: JSON.stringify(payload) }),
  deleteRepo: (repoId: number) => request<void>(`/repositories/${repoId}`, { method: 'DELETE' }),
  importAccountRepos: () =>
    request<{ imported_count: number; repositories: string[] }>('/registry/import-account', { method: 'POST' }),
  syncRepo: (id: number) => request(`/repositories/${id}/sync`, { method: 'POST' }),
  scanRepo: (id: number) => request<RepositoryScan>(`/repositories/${id}/scan`, { method: 'POST' }),
  listScans: (id: number) => request<RepositoryScan[]>(`/repositories/${id}/scans`),
  listSecurityFindings: (id: number) => request<SecurityFinding[]>(`/repositories/${id}/security-findings`),
  assessReadiness: (id: number) => request<ReadinessAssessment>(`/repositories/${id}/readiness`, { method: 'POST' }),
  getLatestReadiness: (id: number) => request<ReadinessAssessment>(`/repositories/${id}/readiness/latest`),

  listIssues: () => request<IssueItem[]>('/issues'),
  auditRepoIssues: (id: number) => request<IssueItem[]>(`/repositories/${id}/issues/audit`, { method: 'POST' }),
  getGoodFirstIssueDrafts: (repoId: number) =>
    request<GoodFirstIssueDraft[]>(`/repositories/${repoId}/good-first-issue-drafts`),
  getIssueImprovement: (issueId: number) => request<IssueImprovement>(`/issues/${issueId}/improvement`),
  getIssueMentorship: (issueId: number) => request<IssueMentorship>(`/issues/${issueId}/mentorship`),

  listContributors: () => request<ContributorItem[]>('/contributors'),
  createContributor: (payload: { login: string; experience_level: string; skills: string[]; interests?: string[] }) =>
    request<ContributorItem>('/contributors', { method: 'POST', body: JSON.stringify(payload) }),
  getContributorRecommendations: (contributorId: number) =>
    request<Array<{ issue_id: number; number: number; title: string; difficulty: string; match_score: number; difficulty_rationale: string }>>(
      `/contributors/${contributorId}/recommendations`
    ),
  onboardContributor: (repoId: number, contributorId: number) =>
    request<{
      repository: string;
      contributor: string;
      architecture_overview: string;
      local_setup_steps: string[];
      contribution_guidelines: string[];
      pre_pr_checklist: string[];
    }>(`/repositories/${repoId}/onboarding/${contributorId}`, { method: 'POST' }),

  listPRs: () => request<PullRequestItem[]>('/pull-requests'),
  analyzePR: (id: number) => request<PullRequestItem>(`/pull-requests/${id}/analyze`, { method: 'POST' }),
  listPRReviews: (prId: number) => request<PRReviewItem[]>(`/pull-requests/${prId}/reviews`),
  submitPRReview: (
    prId: number,
    payload: { reviewer_login: string; review_state: string; summary: string; checklist_results: Record<string, boolean> }
  ) => request<PRReviewItem>(`/pull-requests/${prId}/reviews`, { method: 'POST', body: JSON.stringify(payload) }),
  postPRComment: (prId: number) =>
    request<{ status: string; comment_url: string | null }>(`/pull-requests/${prId}/post-comment`, {
      method: 'POST',
      body: JSON.stringify({ approved: true }),
    }),

  listPolicies: () => request<PolicyItem[]>('/policies'),
  createPolicy: (payload: { name: string; scope: string; repository_id?: number | null; rules: Record<string, unknown> }) =>
    request<PolicyItem>('/policies', { method: 'POST', body: JSON.stringify(payload) }),
  updatePolicy: (id: number, payload: { rules: Record<string, unknown>; change_summary: string }) =>
    request<PolicyItem>(`/policies/${id}`, { method: 'PATCH', body: JSON.stringify(payload) }),
  listPolicyVersions: (id: number) => request<PolicyVersionItem[]>(`/policies/${id}/versions`),
  getRepoCompliance: (repoId: number) =>
    request<{ compliance_rate: number; checks: Array<{ rule: string; status: string; evidence: string }> }>(
      `/repositories/${repoId}/compliance`
    ),
  previewGovernance: (repoId: number) =>
    request<{ previews: Array<{ path: string; action: string; content: string }> }>(
      `/repositories/${repoId}/governance/preview`,
      { method: 'POST', body: JSON.stringify({}) }
    ),
  applyGovernancePR: (repoId: number) =>
    request<{ status: string; pr_url: string | null; files_committed: string[] }>(
      `/repositories/${repoId}/governance/apply-pr`,
      { method: 'POST', body: JSON.stringify({ approved: true }) }
    ),
  protectBranch: (repoId: number) =>
    request<{ status: string; branch: string }>(`/repositories/${repoId}/governance/protect-branch`, {
      method: 'POST',
      body: JSON.stringify({ approved: true }),
    }),
  enforceOrgCheckpoints: (contributionsOnly = false) =>
    request<{ total_evaluated: number; org_compliant_count: number; non_compliant_count: number; reports: OrgCheckpointReport[] }>(
      `/organizations/enforce-checkpoints?contributions_only=${contributionsOnly}`,
      { method: 'POST' }
    ),

  listNotifications: () => request<NotificationItem[]>('/notifications'),
  markNotificationRead: (id: number) => request<NotificationItem>(`/notifications/${id}/read`, { method: 'POST' }),

  listWorkflows: () => request<WorkflowItem[]>('/workflows'),
  createWorkflow: (payload: { name: string; trigger_type: string; description: string; requires_approval: boolean; steps: Array<Record<string, string>> }) =>
    request<WorkflowItem>('/workflows', { method: 'POST', body: JSON.stringify(payload) }),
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
    request<{ enabled: boolean; running: boolean; interval_seconds: number; runs_count: number; last_run_at: string | null }>(
      '/scheduler/status'
    ),
  runSchedulerNow: () =>
    request<{ repositories_processed: number; regressions_detected: number }>('/scheduler/run-now', { method: 'POST' }),

  listAgents: () => request<AgentSpec[]>('/agents'),
  runAgent: (name: string, query: string, useLlm = false) =>
    request<CommandResponse>(`/agents/${name}/run`, { method: 'POST', body: JSON.stringify({ query, use_llm: useLlm }) }),
  queryCommandCenter: (query: string, useLlm = false) =>
    request<CommandResponse>('/command-center/query', { method: 'POST', body: JSON.stringify({ query, use_llm: useLlm }) }),

  listConnections: () => request<GitHubConnection[]>('/connections'),
  createConnection: (payload: { account_login: string; account_type: string; auth_mode: string; token: string; permission_level: string }) =>
    request<GitHubConnection>('/connections', { method: 'POST', body: JSON.stringify(payload) }),
  listAuditEvents: (limit = 50) => request<AuditEventItem[]>(`/audit-events?limit=${limit}`),
  getPulseSignals: () => request<{ available: boolean; error?: string; data: unknown }>('/ecosystem/pulse-signals'),
};
