import React, { createContext, useContext, useEffect, useMemo, useState } from 'react';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { api, useApi } from './api';
import { tellGoogle } from './consent';
import { errorStatus, isRejected } from './errors';

interface User {
  user_id: string;
  email: string;
  name: string;
  followed_teams: string[];
}

/** A part of what the server answers about the seasons, which every page asks for */
interface Seasons {
  moved?: Record<string, string>;
  can_log_in?: boolean;
  can_register?: boolean;
}

interface AuthContextType {
  user: User | null;
  /** Do we know which teams the user follows? Not before we have asked, or when the server does not answer. */
  isKnown: boolean;
  /** Somebody without an account can also follow teams. They are then only saved on this phone or computer. */
  followed: string[];
  follow: (teamId: string, on: boolean) => Promise<void>;
  /** Visitors can have an account. Until then nothing on the site leads to the page where they log in. */
  canLogIn: boolean;
  /** They can also create one. The owner opens for that in the admin panel. */
  canRegister: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string, name: string) => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextType>({} as AuthContextType);

export function useAuth() {
  return useContext(AuthContext);
}

const TOKEN_KEY = 'session_token';
const FOLLOWED_KEY = 'followed_teams';

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [savedTeams, setSavedTeams] = useState<string[]>([]);
  const [isLoading, setIsLoading] = useState(true);

  // What is saved is from when somebody began to follow the team. Since then the club can have changed its name, or gone
  // into another one. The server knows what it is now.
  const seasons = useApi<Seasons>('/seasons').data;
  const moved = seasons?.moved;
  const chosen = user?.followed_teams ?? savedTeams;
  const followed = useMemo(() => [...new Set(chosen.map((id) => moved?.[id] ?? id))], [chosen, moved]);
  const withTeam = (teams: string[], teamId: string, on: boolean) => [
    ...teams.filter((id) => (moved?.[id] ?? id) !== teamId),
    ...(on ? [teamId] : []),
  ];

  const saveTeams = async (teams: string[]) => {
    setSavedTeams(teams);
    await AsyncStorage.setItem(FOLLOWED_KEY, JSON.stringify(teams));
  };

  // Restore what is saved when the app or the page opens
  useEffect(() => {
    (async () => {
      try {
        setSavedTeams(JSON.parse((await AsyncStorage.getItem(FOLLOWED_KEY)) ?? '[]'));
        const savedToken = await AsyncStorage.getItem(TOKEN_KEY);
        if (savedToken) {
          setToken(savedToken);
          setUser(await api<User>('/auth/me', { token: savedToken }));
        }
      } catch (error) {
        // Only forget the session if the server says it is invalid. It may just be out of reach right now.
        if ([401, 403].includes(errorStatus(error) ?? 0)) {
          await AsyncStorage.removeItem(TOKEN_KEY);
          setToken(null);
        }
      } finally {
        setIsLoading(false);
      }
    })();
  }, []);

  const login = async (email: string, password: string) => {
    const session = await api<{ session_token: string; user: User }>('/auth/login', { body: { email, password } });
    await AsyncStorage.setItem(TOKEN_KEY, session.session_token);
    // Teams that were followed without an account come along to the account. One that the server cannot take now waits for
    // the next time, and one that it does not know is forgotten.
    const teams = [...session.user.followed_teams];
    const left: string[] = [];
    for (const teamId of savedTeams.filter((id) => !teams.includes(id))) {
      try {
        await api('/user/follow-team', { body: { team_id: teamId }, token: session.session_token });
        teams.push(teamId);
      } catch (error) {
        if (!isRejected(error)) left.push(teamId);
      }
    }
    await saveTeams(left);
    setToken(session.session_token);
    setUser({ ...session.user, followed_teams: teams });
  };

  const register = async (email: string, password: string, name: string) => {
    await api('/auth/register', { body: { email, password, name } });
  };

  const logout = async () => {
    await AsyncStorage.removeItem(TOKEN_KEY);
    setUser(null);
    setToken(null);
    // The user is logged out here even if the server cannot be reached
    api('/auth/logout', { body: {}, token }).catch(() => {});
  };

  const follow = async (teamId: string, on: boolean) => {
    if (user) {
      await api(`/user/${on ? 'follow' : 'unfollow'}-team`, { body: { team_id: teamId }, token });
      setUser({ ...user, followed_teams: withTeam(user.followed_teams, teamId, on) });
    } else {
      await saveTeams(withTeam(savedTeams, teamId, on));
    }
    if (on) tellGoogle('follow_team', { team: teamId });
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        isKnown: !isLoading && (!!user || !token),
        followed,
        follow,
        canLogIn: !!seasons?.can_log_in,
        canRegister: !!seasons?.can_register,
        login,
        register,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}
