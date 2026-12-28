import { router, useGlobalSearchParams, useLocalSearchParams } from 'expo-router';
import { Platform } from 'react-native';
import { address, useApi } from './api';
import { useWhenReady } from './navigation';

/**
 * Which season to show. It is in the address of the page (?season=2025), so that a link shows the same thing to everybody.
 * `chosen` is what to ask the server for: undefined means the latest season with played matches. `season` is the year to
 * show on the screen, and `latest` is the year that is shown when nobody has chosen.
 */
export function useSeason() {
  // On the web the header needs it too, and it is outside of the page
  const inPage = useLocalSearchParams<{ season?: string }>();
  const anywhere = useGlobalSearchParams<{ season?: string }>();
  const { season } = Platform.OS === 'web' ? anywhere : inPage;
  const inAddress = useWhenReady(Number(season) || undefined);
  const { data } = useApi<{ seasons: number[]; default_season: number }>('/seasons');
  const chosen = inAddress === data?.default_season ? undefined : inAddress;

  return {
    chosen,
    season: chosen ?? data?.default_season,
    latest: data?.default_season,
    seasons: data?.seasons ?? [],
    choose: (year: number) =>
      router.setParams({ season: year === data?.default_season ? undefined : String(year) }),
    /** A link to a page that shows the same season */
    linkTo: (path: string) => address(path, { season: chosen }),
  };
}

// Shown until the backend has answered. The real ones are set in the admin panel.
const STANDARD_MULTIPLIERS: Record<string, number> = {
  Allsvenskan: 3, Superettan: 2.5, 'Division 1': 2, 'Division 2': 1.6, 'Division 3': 1.3,
  'Division 4': 1, 'Division 5': 0.8, 'Division 6': 0.6, 'Division 7': 0.4,
};

/**
 * The divisions that the user can choose between, from the top down. Not all of them have top scorers. The multipliers
 * are for all divisions in Sweden, also those that we have no results for.
 */
export function useDivisions(season?: number) {
  const { data } = useApi<{ divisions: string[]; scorer_divisions: string[]; multipliers: Record<string, number> }>(
    '/divisions', { season }
  );

  return {
    divisions: data?.divisions ?? [],
    scorerDivisions: data?.scorer_divisions ?? [],
    multipliers: data?.multipliers ?? STANDARD_MULTIPLIERS,
  };
}
