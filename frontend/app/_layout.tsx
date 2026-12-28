import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import React from 'react';
import { Frame } from '../components/Frame';
import { AuthProvider } from '../lib/auth';
import { isRejected } from '../lib/errors';
import { NotificationProvider } from '../lib/notifications';

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: (failures, error) => failures < 2 && !isRejected(error),
      staleTime: 1000 * 60 * 5,
    },
  },
});

export default function RootLayout() {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <NotificationProvider>
          <Frame />
        </NotificationProvider>
      </AuthProvider>
    </QueryClientProvider>
  );
}
