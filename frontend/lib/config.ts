import { Platform } from 'react-native';

// The address of the backend, without /api. See .env.example.
export const BACKEND_URL = (process.env.EXPO_PUBLIC_BACKEND_URL || '').replace(/\/+$/, '');

// On web an empty address means the same host as the page itself. A phone has no such host.
if (Platform.OS !== 'web' && !BACKEND_URL) {
  console.error('EXPO_PUBLIC_BACKEND_URL saknas, så appen kan inte hämta någon data. Se .env.example.');
}

export const API_BASE = `${BACKEND_URL}/api`;

// The address of the site itself, for search engines and for links that somebody shares. In the apps it is the backend's.
export const SITE_URL = (process.env.EXPO_PUBLIC_SITE_URL || BACKEND_URL).replace(/\/+$/, '');
