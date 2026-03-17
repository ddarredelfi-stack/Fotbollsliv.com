import React, { createContext, useContext, useEffect, useRef, useState, useCallback } from 'react';
import { Platform } from 'react-native';
import * as Notifications from 'expo-notifications';
import * as Device from 'expo-device';
import Constants from 'expo-constants';
import axios from 'axios';
import { API_BASE } from './config';
import { useAuth } from './auth';

Notifications.setNotificationHandler({
  handleNotification: async () => ({
    shouldShowAlert: true,
    shouldPlaySound: true,
    shouldSetBadge: true,
  }),
});

interface NotificationContextType {
  pushToken: string | null;
  notificationsEnabled: boolean;
  toggleNotifications: () => Promise<void>;
  checkForUpdates: () => Promise<any[]>;
}

const NotificationContext = createContext<NotificationContextType>({
  pushToken: null,
  notificationsEnabled: false,
  toggleNotifications: async () => {},
  checkForUpdates: async () => [],
});

export const useNotifications = () => useContext(NotificationContext);

async function registerForPushNotifications(): Promise<string | null> {
  try {
    if (Platform.OS === 'web') {
      return null;
    }
    if (!Device.isDevice) {
      return null;
    }
    const { status: existing } = await Notifications.getPermissionsAsync();
    let finalStatus = existing;
    if (existing !== 'granted') {
      const { status } = await Notifications.requestPermissionsAsync();
      finalStatus = status;
    }
    if (finalStatus !== 'granted') {
      return null;
    }
    const projectId = Constants.expoConfig?.extra?.eas?.projectId;
    if (!projectId) {
      // No EAS project configured yet — skip push token registration
      return null;
    }
    const token = await Notifications.getExpoPushTokenAsync({ projectId });
    return token.data;
  } catch (e) {
    return null;
  }
}

export function NotificationProvider({ children }: { children: React.ReactNode }) {
  const [pushToken, setPushToken] = useState<string | null>(null);
  const [notificationsEnabled, setNotificationsEnabled] = useState(false);
  const { user } = useAuth();
  const notificationListener = useRef<any>();
  const responseListener = useRef<any>();

  useEffect(() => {
    registerForPushNotifications().then((token) => {
      if (token) {
        setPushToken(token);
        setNotificationsEnabled(true);
      }
    });

    notificationListener.current = Notifications.addNotificationReceivedListener((notification) => {
      // Handle received notification
    });

    responseListener.current = Notifications.addNotificationResponseReceivedListener((response) => {
      // Handle notification tap
    });

    return () => {
      if (notificationListener.current) {
        Notifications.removeNotificationSubscription(notificationListener.current);
      }
      if (responseListener.current) {
        Notifications.removeNotificationSubscription(responseListener.current);
      }
    };
  }, []);

  // Register token + followed teams when user or token changes
  useEffect(() => {
    if (pushToken && user?.followed_teams?.length) {
      axios.post(`${API_BASE}/notifications/register`, {
        push_token: pushToken,
        team_ids: user.followed_teams,
      }).catch(() => {});
    }
  }, [pushToken, user?.followed_teams]);

  const toggleNotifications = useCallback(async () => {
    if (notificationsEnabled) {
      setNotificationsEnabled(false);
      if (pushToken) {
        await axios.post(`${API_BASE}/notifications/update-teams`, {
          push_token: pushToken,
          team_ids: user?.followed_teams || [],
          enabled: false,
        }).catch(() => {});
      }
    } else {
      const token = await registerForPushNotifications();
      if (token) {
        setPushToken(token);
        setNotificationsEnabled(true);
        if (user?.followed_teams?.length) {
          await axios.post(`${API_BASE}/notifications/register`, {
            push_token: token,
            team_ids: user.followed_teams,
          }).catch(() => {});
        }
      }
    }
  }, [notificationsEnabled, pushToken, user?.followed_teams]);

  const checkForUpdates = useCallback(async () => {
    const teamIds = user?.followed_teams || [];
    if (!teamIds.length) return [];

    try {
      const resp = await axios.post(`${API_BASE}/notifications/check-updates`, {
        push_token: pushToken || 'web-user',
        team_ids: teamIds,
      });
      const updates = resp.data?.updates || [];

      // Show local notification for each update
      for (const update of updates) {
        await Notifications.scheduleNotificationAsync({
          content: {
            title: update.title,
            body: update.body,
            data: { team_name: update.team_name },
          },
          trigger: null, // Immediate
        });
      }
      return updates;
    } catch {
      return [];
    }
  }, [user?.followed_teams, pushToken]);

  return (
    <NotificationContext.Provider value={{ pushToken, notificationsEnabled, toggleNotifications, checkForUpdates }}>
      {children}
    </NotificationContext.Provider>
  );
}
