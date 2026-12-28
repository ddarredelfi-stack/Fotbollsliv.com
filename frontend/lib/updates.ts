import AsyncStorage from '@react-native-async-storage/async-storage';
import { api } from './api';

const DEVICE_ID_KEY = 'device_id';

/** Lets the server remember what this particular phone or browser has already been told */
async function getDeviceId(): Promise<string> {
  let id = await AsyncStorage.getItem(DEVICE_ID_KEY);
  if (!id) {
    id = `${Date.now().toString(36)}-${Math.random().toString(36).slice(2)}`;
    await AsyncStorage.setItem(DEVICE_ID_KEY, id);
  }
  return id;
}

/** What has happened to the teams since the user last asked */
export async function checkForUpdates(teamIds: string[]): Promise<string[]> {
  const { updates } = await api<{ updates: { body: string }[] }>('/notifications/check-updates', {
    body: { push_token: await getDeviceId(), team_ids: teamIds },
  });
  return updates.map((update) => update.body);
}
