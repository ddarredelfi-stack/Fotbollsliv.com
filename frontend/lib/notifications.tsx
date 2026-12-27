import React, { createContext, useContext, useEffect, useState, useCallback } from 'react';
import { Platform } from 'react-native';
import * as Notifications from 'expo-notifications';
import * as Device from 'expo-device';
import Constants from 'expo-constants';
import AsyncStorage from '@react-native-async-storage/async-storage';
import axios from 'axios';
import { API_BASE } from './config';
import { useAuth } from './auth';
import { errorMessage } from './errors';

Notifications.setNotificationHandler({
  handleNotification: async () => ({
    shouldShowBanner: true,
    shouldShowList: true,
    shouldPlaySound: true,
    shouldSetBadge: true,
  }),
});

interface NotificationContextType {
  pushToken: string | null;
  notificationsEnabled: boolean;
  /** Returns the reason, to show the user, if it did not work */
  toggleNotifications: () => Promise<string | undefined>;
  checkForUpdates: () => Promise<any[]>;
}

const NotificationContext = createContext<NotificationContextType>({
  pushToken: null,
  notificationsEnabled: false,
  toggleNotifications: async () => undefined,
  checkForUpdates: async () => [],
});

export const useNotifications = () => useContext(NotificationContext);

const TURNED_OFF_KEY = 'notifications_turned_off';
const DEVICE_ID_KEY = 'device_id';

/** Returns either the push token or the problem to show the user */
async function registerForPushNotifications(): Promise<{ token?: string; problem?: string }> {
  try {
    if (Platform.OS === 'web') {
      return { problem: 'Push-notiser finns bara i mobilappen.' };
    }
    if (!Device.isDevice) {
      return { problem: 'Push-notiser fungerar bara på en riktig telefon.' };
    }
    const projectId = Constants.expoConfig?.extra?.eas?.projectId;
    if (!projectId) {
      // Added to app.json by "eas init", see README.md
      return { problem: 'Push-notiser är inte tillgängliga i den här versionen av appen.' };
    }
    if (Platform.OS === 'android') {
      // Android 13+ does not ask for permission until the app has a channel
      await Notifications.setNotificationChannelAsync('default', {
        name: 'Matcher',
        importance: Notifications.AndroidImportance.DEFAULT,
      });
    }
    const { status: existing } = await Notifications.getPermissionsAsync();
    let finalStatus = existing;
    if (existing !== 'granted') {
      const { status } = await Notifications.requestPermissionsAsync();
      finalStatus = status;
    }
    if (finalStatus !== 'granted') {
      return { problem: 'Tillåt notiser för Fotbollsliv i telefonens inställningar först.' };
    }
    const token = await Notifications.getExpoPushTokenAsync({ projectId });
    return { token: token.data };
  } catch (e) {
    console.warn('Push registration failed', e);
    return { problem: 'Push-notiser kunde inte aktiveras. Försök igen om en stund.' };
  }
}

/** Lets the server remember what this particular device has already been told */
async function getDeviceId(): Promise<string> {
  let id = await AsyncStorage.getItem(DEVICE_ID_KEY);
  if (!id) {
    id = `${Date.now().toString(36)}-${Math.random().toString(36).slice(2)}`;
    await AsyncStorage.setItem(DEVICE_ID_KEY, id);
  }
  return id;
}

export function NotificationProvider({ children }: { children: React.ReactNode }) {
  const [pushToken, setPushToken] = useState<string | null>(null);
  const [notificationsEnabled, setNotificationsEnabled] = useState(false);
  const { user, token: sessionToken, loading } = useAuth();

  const enable = useCallback(async () => {
    const { token, problem } = await registerForPushNotifications();
    if (token) {
      setPushToken(token);
      setNotificationsEnabled(true);
    }
    return problem;
  }, []);

  useEffect(() => {
    AsyncStorage.getItem(TURNED_OFF_KEY).then((turnedOff) => {
      if (!turnedOff) enable();
    });
  }, [enable]);

  // Register token + followed teams, again when they change. Not while the account is unknown (still loading, or the
  // server did not answer), since that would look like the user follows no teams.
  const accountKnown = !loading && (!!user || !sessionToken);
  useEffect(() => {
    if (notificationsEnabled && accountKnown) {
      axios.post(`${API_BASE}/notifications/register`, {
        push_token: pushToken,
        team_ids: user?.followed_teams || [],
      }).catch(() => {});
    }
  }, [pushToken, notificationsEnabled, accountKnown, user?.followed_teams]);

  const toggleNotifications = useCallback(async () => {
    if (!notificationsEnabled) {
      await AsyncStorage.removeItem(TURNED_OFF_KEY);
      return enable();
    }
    try {
      await axios.post(`${API_BASE}/notifications/update-teams`, {
        push_token: pushToken,
        team_ids: user?.followed_teams || [],
        enabled: false,
      });
    } catch (error) {
      return errorMessage(error);
    }
    setNotificationsEnabled(false);
    await AsyncStorage.setItem(TURNED_OFF_KEY, 'true');
  }, [notificationsEnabled, enable, pushToken, user?.followed_teams]);

  const checkForUpdates = useCallback(async () => {
    const teamIds = user?.followed_teams || [];
    if (!teamIds.length) return [];

    const resp = await axios.post(`${API_BASE}/notifications/check-updates`, {
      push_token: await getDeviceId(),
      team_ids: teamIds,
    });
    const updates = resp.data?.updates || [];

    // Show local notification for each update. Never enabled on web, where it is not possible.
    if (notificationsEnabled) {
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
    }
    return updates;
  }, [user?.followed_teams, notificationsEnabled]);

  return (
    <NotificationContext.Provider value={{ pushToken, notificationsEnabled, toggleNotifications, checkForUpdates }}>
      {children}
    </NotificationContext.Provider>
  );
}
