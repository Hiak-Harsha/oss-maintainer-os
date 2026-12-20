import { api, NotificationItem } from '../api/client';

export default function NotificationsPage({
  notifications,
  runAction,
}: {
  notifications: NotificationItem[];
  runAction: (fn: () => Promise<unknown>, successMessage?: string) => Promise<void>;
}) {
  return (
    <div className="rounded-[12px] border border-[#E4E4E0] bg-white p-6">
      <h2 className="editorial-heading mb-4 text-lg font-semibold">Maintainer Alert Inbox</h2>
      {notifications.length === 0 ? (
        <p className="text-sm text-[#52525B]">No notifications recorded.</p>
      ) : (
        <div className="divide-y divide-[#E4E4E0]">
          {notifications.map((n) => (
            <div key={n.id} className="flex items-center justify-between gap-4 py-3.5">
              <div>
                <p className="text-sm font-medium">{n.title}</p>
                <p className="text-xs text-[#52525B]">{n.context}</p>
                {n.recommended_action && <p className="mt-0.5 text-xs text-[#1E3A5F]">{n.recommended_action}</p>}
              </div>
              {!n.is_read && (
                <button
                  type="button"
                  onClick={() => void runAction(() => api.markNotificationRead(n.id), 'Notification marked as read.')}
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
  );
}
