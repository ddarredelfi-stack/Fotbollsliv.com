import React, { createContext, useContext, useEffect, useState, useCallback } from 'react';
import { Platform } from 'react-native';
import * as Notifications from 'expo-notifications';
import * as Device from 'expo-device';
import Constants from 'expo-constants';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { api } from './api';
import { useAuth } from './auth';
import { errorMessage, isRejected } from './errors';

/** False in notifications.web.tsx, which the site has instead of this file */
export const canNotify = true;

Notifications.setNotificationHandler({
  handleNotification: async () => ({
    shouldShowBanner: true,
    shouldShowList: true,
    shouldPlaySound: true,
    shouldSetBadge: true,
  }),
});

interface NotificationContextType {
  notificationsEnabled: boolean;
  /** Returns the reason, to show the user, if it did not work */
  toggleNotifications: () => Promise<string | undefined>;
}

const NotificationContext = createContext<NotificationContextType>({
  notificationsEnabled: false,
  toggleNotifications: async () => undefined,
});

export const useNotifications = () => useContext(NotificationContext);

const TURNED_OFF_KEY = 'notifications_turned_off';

/** Returns either the push token or the problem to show the user */
async function registerForPushNotifications(): Promise<{ token?: string; problem?: string }> {
  try {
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

export function NotificationProvider({ children }: { children: React.ReactNode }) {
  const [pushToken, setPushToken] = useState<string | null>(null);
  const [notificationsEnabled, setNotificationsEnabled] = useState(false);
  const { followed, isKnown } = useAuth();

  /** With the teams when somebody has used the switch. Then the server has to say yes first, since it may be full. */
  const enable = useCallback(async (teamIds?: string[]) => {
    const { token, problem } = await registerForPushNotifications();
    if (!token) return problem;
    try {
      if (teamIds) await api('/notifications/register', { body: { push_token: token, team_ids: teamIds } });
    } catch (error) {
      return errorMessage(error);
    }
    setPushToken(token);
    setNotificationsEnabled(true);
  }, []);

  useEffect(() => {
    AsyncStorage.getItem(TURNED_OFF_KEY).then((turnedOff) => {
      if (!turnedOff) enable();
    });
  }, [enable]);

  // Register token + followed teams, again when they change. Not while the account is unknown, since that would look like
  // the user follows no teams.
  useEffect(() => {
    if (notificationsEnabled && isKnown) {
      api('/notifications/register', { body: { push_token: pushToken, team_ids: followed } }).catch((error) => {
        if (isRejected(error)) setNotificationsEnabled(false);
      });
    }
  }, [pushToken, notificationsEnabled, isKnown, followed]);

  const toggleNotifications = useCallback(async () => {
    if (!notificationsEnabled) {
      await AsyncStorage.removeItem(TURNED_OFF_KEY);
      return enable(followed);
    }
    try {
      await api('/notifications/update-teams', { body: { push_token: pushToken, team_ids: followed, enabled: false } });
    } catch (error) {
      return errorMessage(error);
    }
    setNotificationsEnabled(false);
    await AsyncStorage.setItem(TURNED_OFF_KEY, 'true');
  }, [notificationsEnabled, enable, pushToken, followed]);

  return (
    <NotificationContext.Provider value={{ notificationsEnabled, toggleNotifications }}>
      {children}
    </NotificationContext.Provider>
  );
}
