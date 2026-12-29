import AsyncStorage from '@react-native-async-storage/async-storage';
import { api } from './api';

const SEEN_KEY = 'seen_teams';

interface UpdatesAnswer {
  updates: { body: string }[];
  /** How many matches the teams have played, and their places. This phone or browser sends it with the next question. */
  seen: object;
}

/** What has happened to the teams since the user last asked */
export async function checkForUpdates(teamIds: string[]): Promise<string[]> {
  const saved = await AsyncStorage.getItem(SEEN_KEY);
  const { updates, seen } = await api<UpdatesAnswer>('/notifications/check-updates', {
    body: { team_ids: teamIds, seen: saved && JSON.parse(saved) },
  });
  await AsyncStorage.setItem(SEEN_KEY, JSON.stringify(seen));
  return updates.map((update) => update.body);
}
