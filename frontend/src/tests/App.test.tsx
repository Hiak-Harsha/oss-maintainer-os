import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import App from '../App';

describe('OSS Maintainer OS Dashboard', () => {
  beforeEach(() => {
    window.location.hash = '';
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes('/analytics/overview')) {
          return new Response(
            JSON.stringify({
              repositories_count: 1,
              average_health_score: 78.5,
              average_readiness_score: 72.0,
              open_issues_total: 2,
              pending_prs_total: 1,
              unread_alerts_count: 1,
              contributors_count: 1,
              repositories: [
                {
                  repository_id: 1,
                  full_name: 'Hiak-Harsha/opensource-pulse',
                  project_health_score: 78.5,
                  pr_merge_rate: 80.0,
                  issues_open: 2,
                  prs_open: 1,
                  health_components: {
                    engineering_scan_score: 80,
                    contribution_readiness_score: 72,
                    ci_reliability_score: 85,
                  },
                },
              ],
            }),
            { status: 200 }
          );
        }
        if (url.includes('/repositories') && !url.includes('/readiness')) {
          return new Response(
            JSON.stringify([
              {
                id: 1,
                owner: 'Hiak-Harsha',
                name: 'opensource-pulse',
                full_name: 'Hiak-Harsha/opensource-pulse',
                html_url: 'https://github.com/Hiak-Harsha/opensource-pulse',
                local_path: null,
                description: 'Community intel',
                primary_language: 'Python',
                default_branch: 'master',
                category: 'general',
                project_group: 'default',
                stars_count: 1,
                open_issues_count: 2,
                license_spdx: 'MIT',
                last_synced_at: null,
              },
            ]),
            { status: 200 }
          );
        }
        if (url.includes('/pulse-signals')) {
          return new Response(JSON.stringify({ available: false, error: 'offline', data: [] }), { status: 200 });
        }
        if (url.includes('/scheduler/status')) {
          return new Response(JSON.stringify({ enabled: true, running: true }), { status: 200 });
        }
        return new Response(JSON.stringify([]), { status: 200 });
      })
    );
  });

  it('renders overview and switches lazy-loaded screens cleanly', async () => {
    render(<App />);
    expect(screen.getByText('OSS Maintainer OS')).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getByText('Hiak-Harsha/opensource-pulse')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /AI Command/i }));
    await waitFor(() => {
      expect(screen.getByText('Maintainer AI Command Center')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Settings/i }));
    await waitFor(() => {
      expect(screen.getByText('GitHub Connections (Encrypted Vault)')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Register Repo/i }));
    expect(screen.getByText('Register GitHub Repository')).toBeInTheDocument();
  });
});
