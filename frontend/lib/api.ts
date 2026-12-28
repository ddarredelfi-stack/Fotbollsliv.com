import { keepPreviousData, useInfiniteQuery, useQuery } from '@tanstack/react-query';
import { API_BASE } from './config';
import { ApiError } from './errors';
import { savedAnswer } from './pageData';

type Params = Record<string, string | number | undefined>;

/** "/stats" and { season: 2025 } → "/stats?season=2025". What is undefined is left out. */
export function address(path: string, params: Params = {}): string {
  const query = Object.entries(params)
    .filter(([, value]) => value !== undefined && value !== '')
    .map(([key, value]) => `${key}=${encodeURIComponent(value!)}`);
  return query.length ? `${path}?${query.join('&')}` : path;
}

/** Sends a POST if there is a body */
export async function api<T>(path: string, { body, token }: { body?: object; token?: string | null } = {}): Promise<T> {
  let response: Response;
  try {
    response = await fetch(API_BASE + path, {
      method: body ? 'POST' : 'GET',
      headers: { ...(body && { 'Content-Type': 'application/json' }), ...(token && { 'X-Session-Token': token }) },
      body: body && JSON.stringify(body),
    });
  } catch {
    throw new ApiError();
  }
  const data = await response.json().catch(() => undefined);
  if (!response.ok || data === undefined) {
    throw new ApiError(response.status, typeof data?.detail === 'string' ? data.detail : undefined);
  }
  return data;
}

interface Options {
  enabled?: boolean;
  /** Show the last answer until the new one is here, for example while somebody is typing */
  keepPrevious?: boolean;
}

/** An answer from the API: first the one that is saved in the page, if there is any, and then a new one */
export function useApi<T>(path: string, params?: Params, { enabled, keepPrevious }: Options = {}) {
  const url = address(path, params);
  return useQuery<T>({
    queryKey: [url],
    queryFn: () => api<T>(url),
    initialData: enabled === false ? undefined : savedAnswer<T>(url),
    initialDataUpdatedAt: 0,
    placeholderData: keepPrevious ? keepPreviousData : undefined,
    enabled,
  });
}

/** For long lists that the server divides into pages */
export function useApiPages<T extends { page: number; total_pages: number }>(path: string, params?: Params) {
  const url = address(path, params);
  const first = savedAnswer<T>(url);
  return useInfiniteQuery({
    queryKey: [url, 'pages'],
    queryFn: ({ pageParam }) => api<T>(address(path, { ...params, page: pageParam })),
    initialPageParam: 1,
    getNextPageParam: (last) => (last.page < last.total_pages ? last.page + 1 : undefined),
    initialData: first && { pages: [first], pageParams: [1] },
    initialDataUpdatedAt: 0,
    placeholderData: keepPreviousData,
  });
}
