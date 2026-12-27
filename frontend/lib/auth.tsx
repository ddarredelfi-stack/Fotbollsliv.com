import React, { createContext, useContext, useState, useEffect } from 'react';
import AsyncStorage from '@react-native-async-storage/async-storage';
import axios from 'axios';
import { API_BASE } from './config';
import { errorStatus } from './errors';

interface User {
  user_id: string;
  email: string;
  name: string;
  followed_teams: string[];
}

interface AuthContextType {
  user: User | null;
  token: string | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string, name: string) => Promise<void>;
  logout: () => Promise<void>;
  followTeam: (teamId: string) => Promise<void>;
  unfollowTeam: (teamId: string) => Promise<void>;
  isFollowing: (teamId: string) => boolean;
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextType>({} as AuthContextType);

export function useAuth() {
  return useContext(AuthContext);
}

function authHeaders(token: string | null) {
  return token ? { 'X-Session-Token': token } : {};
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  // Restore session on mount
  useEffect(() => {
    (async () => {
      try {
        const savedToken = await AsyncStorage.getItem('session_token');
        if (savedToken) {
          setToken(savedToken);
          const res = await axios.get(`${API_BASE}/auth/me`, { headers: authHeaders(savedToken) });
          setUser(res.data);
        }
      } catch (error) {
        // Only forget the session if the server says it is invalid. It may just be out of reach right now.
        if ([401, 403].includes(errorStatus(error) ?? 0)) {
          await AsyncStorage.removeItem('session_token');
          setToken(null);
        }
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  const login = async (email: string, password: string) => {
    const res = await axios.post(`${API_BASE}/auth/login`, { email, password });
    const sessionToken = res.data.session_token;
    const userData = res.data.user;
    if (!sessionToken) throw new Error('Ingen session mottagen');
    await AsyncStorage.setItem('session_token', sessionToken);
    setToken(sessionToken);
    setUser(userData);
  };

  const register = async (email: string, password: string, name: string) => {
    await axios.post(`${API_BASE}/auth/register`, { email, password, name });
  };

  const logout = async () => {
    await AsyncStorage.removeItem('session_token');
    setUser(null);
    setToken(null);
    // The user is logged out here even if the server cannot be reached
    axios.post(`${API_BASE}/auth/logout`, null, { headers: authHeaders(token) }).catch(() => {});
  };

  const refreshUser = async () => {
    if (!token) return;
    try {
      const res = await axios.get(`${API_BASE}/auth/me`, { headers: authHeaders(token) });
      setUser(res.data);
    } catch {}
  };

  const followTeam = async (teamId: string) => {
    if (!token) throw new Error('Ej inloggad');
    await axios.post(`${API_BASE}/user/follow-team`, { team_id: teamId }, { headers: authHeaders(token) });
    await refreshUser();
  };

  const unfollowTeam = async (teamId: string) => {
    if (!token) throw new Error('Ej inloggad');
    await axios.post(`${API_BASE}/user/unfollow-team`, { team_id: teamId }, { headers: authHeaders(token) });
    await refreshUser();
  };

  const isFollowing = (teamId: string) => {
    return user?.followed_teams?.includes(teamId) || false;
  };

  return (
    <AuthContext.Provider value={{ user, token, loading, login, register, logout, followTeam, unfollowTeam, isFollowing, refreshUser }}>
      {children}
    </AuthContext.Provider>
  );
}
