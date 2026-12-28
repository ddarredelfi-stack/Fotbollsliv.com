import type React from 'react';

// Expo can not send push notifications to a browser, so the site is not weighed down by the code for them. The apps have
// notifications.tsx.

export const canNotify = false;

export function NotificationProvider({ children }: { children: React.ReactNode }) {
  return children;
}

export function useNotifications() {
  return { notificationsEnabled: false, toggleNotifications: async (): Promise<string | undefined> => undefined };
}
