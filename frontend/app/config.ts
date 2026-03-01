import { Platform } from 'react-native';

const BACKEND_URL = process.env.EXPO_PUBLIC_BACKEND_URL || '';

export const API_BASE = Platform.OS === 'web' ? '/api' : `${BACKEND_URL}/api`;
