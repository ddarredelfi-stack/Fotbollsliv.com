import React, { useState } from 'react';
import {
  View,
  Text,
  StyleSheet,
  ScrollView,
  TextInput,
  TouchableOpacity,
  ActivityIndicator,
  Alert,
  KeyboardAvoidingView,
  Platform,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { Ionicons } from '@expo/vector-icons';
import axios from 'axios';

const API_BASE = 'https://skytteliga-stats.preview.emergentagent.com/api';

interface User {
  id: string;
  email: string;
  username?: string;
}

export default function ProfileScreen() {
  const [isLoggedIn, setIsLoggedIn] = useState(false);
  const [user, setUser] = useState<User | null>(null);
  const [isLoginMode, setIsLoginMode] = useState(true);
  const [isLoading, setIsLoading] = useState(false);
  
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [username, setUsername] = useState('');

  const handleLogin = async () => {
    if (!email || !password) {
      Alert.alert('Fel', 'Vänligen fyll i e-post och lösenord');
      return;
    }
    
    setIsLoading(true);
    try {
      const response = await axios.post(`${API_BASE}/auth/login`, {
        email,
        password,
      });
      
      if (response.data) {
        setUser(response.data.user || { id: '1', email });
        setIsLoggedIn(true);
        setEmail('');
        setPassword('');
      }
    } catch (error: any) {
      const message = error.response?.data?.detail || 'Inloggningen misslyckades';
      Alert.alert('Fel', message);
    } finally {
      setIsLoading(false);
    }
  };

  const handleRegister = async () => {
    if (!email || !password) {
      Alert.alert('Fel', 'Vänligen fyll i e-post och lösenord');
      return;
    }
    
    setIsLoading(true);
    try {
      const response = await axios.post(`${API_BASE}/auth/register`, {
        email,
        password,
        username: username || undefined,
      });
      
      if (response.data) {
        Alert.alert('Lyckades', 'Konto skapat! Du kan nu logga in.', [
          { text: 'OK', onPress: () => setIsLoginMode(true) }
        ]);
        setEmail('');
        setPassword('');
        setUsername('');
      }
    } catch (error: any) {
      const message = error.response?.data?.detail || 'Registreringen misslyckades';
      Alert.alert('Fel', message);
    } finally {
      setIsLoading(false);
    }
  };

  const handleLogout = () => {
    Alert.alert(
      'Logga ut',
      'Är du säker på att du vill logga ut?',
      [
        { text: 'Avbryt', style: 'cancel' },
        { 
          text: 'Logga ut', 
          style: 'destructive',
          onPress: () => {
            setUser(null);
            setIsLoggedIn(false);
          }
        }
      ]
    );
  };

  if (isLoggedIn && user) {
    return (
      <SafeAreaView style={styles.container} edges={['top']}>
        <ScrollView style={styles.scrollView} showsVerticalScrollIndicator={false}>
          <View style={styles.profileHeader}>
            <View style={styles.avatarContainer}>
              <Ionicons name="person" size={48} color="#ffc107" />
            </View>
            <Text style={styles.welcomeText}>Välkommen!</Text>
            <Text style={styles.emailText}>{user.email}</Text>
          </View>

          <View style={styles.section}>
            <Text style={styles.sectionTitle}>Konto</Text>
            
            <View style={styles.infoCard}>
              <View style={styles.infoRow}>
                <Ionicons name="mail" size={20} color="#9ca3af" />
                <Text style={styles.infoLabel}>E-post</Text>
                <Text style={styles.infoValue}>{user.email}</Text>
              </View>
              {user.username && (
                <View style={styles.infoRow}>
                  <Ionicons name="person" size={20} color="#9ca3af" />
                  <Text style={styles.infoLabel}>Användarnamn</Text>
                  <Text style={styles.infoValue}>{user.username}</Text>
                </View>
              )}
            </View>
          </View>

          <View style={styles.section}>
            <Text style={styles.sectionTitle}>Om appen</Text>
            <View style={styles.infoCard}>
              <View style={styles.aboutRow}>
                <Ionicons name="football" size={20} color="#ffc107" />
                <Text style={styles.aboutText}>Skytteliga Stats</Text>
              </View>
              <Text style={styles.aboutDescription}>
                Följ svensk fotboll från Allsvenskan till Division 3. Se maratontabellen 
                och skytteligan med viktade poäng baserat på spelarens division.
              </Text>
              <Text style={styles.versionText}>Version 1.0.0</Text>
            </View>
          </View>

          <TouchableOpacity style={styles.logoutButton} onPress={handleLogout}>
            <Ionicons name="log-out" size={20} color="#ef4444" />
            <Text style={styles.logoutText}>Logga ut</Text>
          </TouchableOpacity>
        </ScrollView>
      </SafeAreaView>
    );
  }

  return (
    <SafeAreaView style={styles.container} edges={['top']}>
      <KeyboardAvoidingView 
        behavior={Platform.OS === 'ios' ? 'padding' : 'height'}
        style={styles.keyboardView}
      >
        <ScrollView 
          style={styles.scrollView} 
          showsVerticalScrollIndicator={false}
          keyboardShouldPersistTaps="handled"
        >
          <View style={styles.authHeader}>
            <View style={styles.logoContainer}>
              <Ionicons name="football" size={48} color="#ffc107" />
            </View>
            <Text style={styles.authTitle}>Skytteliga Stats</Text>
            <Text style={styles.authSubtitle}>
              {isLoginMode ? 'Logga in på ditt konto' : 'Skapa ett nytt konto'}
            </Text>
          </View>

          <View style={styles.authForm}>
            {!isLoginMode && (
              <View style={styles.inputContainer}>
                <Ionicons name="person-outline" size={20} color="#6b7280" style={styles.inputIcon} />
                <TextInput
                  style={styles.input}
                  placeholder="Användarnamn (valfritt)"
                  placeholderTextColor="#6b7280"
                  value={username}
                  onChangeText={setUsername}
                  autoCapitalize="none"
                />
              </View>
            )}

            <View style={styles.inputContainer}>
              <Ionicons name="mail-outline" size={20} color="#6b7280" style={styles.inputIcon} />
              <TextInput
                style={styles.input}
                placeholder="E-postadress"
                placeholderTextColor="#6b7280"
                value={email}
                onChangeText={setEmail}
                autoCapitalize="none"
                keyboardType="email-address"
              />
            </View>

            <View style={styles.inputContainer}>
              <Ionicons name="lock-closed-outline" size={20} color="#6b7280" style={styles.inputIcon} />
              <TextInput
                style={styles.input}
                placeholder="Lösenord"
                placeholderTextColor="#6b7280"
                value={password}
                onChangeText={setPassword}
                secureTextEntry
              />
            </View>

            <TouchableOpacity 
              style={styles.submitButton}
              onPress={isLoginMode ? handleLogin : handleRegister}
              disabled={isLoading}
            >
              {isLoading ? (
                <ActivityIndicator color="#0a1628" />
              ) : (
                <Text style={styles.submitButtonText}>
                  {isLoginMode ? 'Logga in' : 'Skapa konto'}
                </Text>
              )}
            </TouchableOpacity>

            <TouchableOpacity 
              style={styles.switchModeButton}
              onPress={() => setIsLoginMode(!isLoginMode)}
            >
              <Text style={styles.switchModeText}>
                {isLoginMode 
                  ? 'Har du inget konto? Skapa ett här' 
                  : 'Har du redan ett konto? Logga in'}
              </Text>
            </TouchableOpacity>
          </View>

          {/* Guest Info */}
          <View style={styles.guestInfo}>
            <Ionicons name="information-circle" size={20} color="#9ca3af" />
            <Text style={styles.guestInfoText}>
              Du kan använda appen utan att logga in. Skapa ett konto för att spara 
              favoriter och få personliga notiser.
            </Text>
          </View>
        </ScrollView>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#0a1628',
  },
  keyboardView: {
    flex: 1,
  },
  scrollView: {
    flex: 1,
  },
  profileHeader: {
    alignItems: 'center',
    paddingVertical: 32,
    paddingHorizontal: 16,
  },
  avatarContainer: {
    width: 96,
    height: 96,
    borderRadius: 48,
    backgroundColor: '#1e3a5f',
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: 16,
  },
  welcomeText: {
    fontSize: 24,
    fontWeight: 'bold',
    color: '#ffffff',
    marginBottom: 4,
  },
  emailText: {
    fontSize: 14,
    color: '#9ca3af',
  },
  section: {
    paddingHorizontal: 16,
    marginBottom: 24,
  },
  sectionTitle: {
    fontSize: 16,
    fontWeight: '600',
    color: '#9ca3af',
    marginBottom: 12,
    marginLeft: 4,
  },
  infoCard: {
    backgroundColor: '#0f172a',
    borderRadius: 12,
    padding: 16,
    borderWidth: 1,
    borderColor: '#1e3a5f',
  },
  infoRow: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingVertical: 12,
    borderBottomWidth: 1,
    borderBottomColor: '#1e3a5f',
  },
  infoLabel: {
    color: '#9ca3af',
    fontSize: 14,
    marginLeft: 12,
    flex: 1,
  },
  infoValue: {
    color: '#ffffff',
    fontSize: 14,
  },
  aboutRow: {
    flexDirection: 'row',
    alignItems: 'center',
    marginBottom: 12,
    gap: 10,
  },
  aboutText: {
    color: '#ffffff',
    fontSize: 16,
    fontWeight: '600',
  },
  aboutDescription: {
    color: '#9ca3af',
    fontSize: 14,
    lineHeight: 20,
  },
  versionText: {
    color: '#6b7280',
    fontSize: 12,
    marginTop: 12,
  },
  logoutButton: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    marginHorizontal: 16,
    marginBottom: 32,
    paddingVertical: 14,
    backgroundColor: 'rgba(239, 68, 68, 0.1)',
    borderRadius: 12,
    borderWidth: 1,
    borderColor: '#ef4444',
    gap: 8,
  },
  logoutText: {
    color: '#ef4444',
    fontSize: 16,
    fontWeight: '600',
  },
  authHeader: {
    alignItems: 'center',
    paddingVertical: 40,
    paddingHorizontal: 16,
  },
  logoContainer: {
    width: 80,
    height: 80,
    borderRadius: 40,
    backgroundColor: '#1e3a5f',
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: 16,
  },
  authTitle: {
    fontSize: 26,
    fontWeight: 'bold',
    color: '#ffffff',
    marginBottom: 8,
  },
  authSubtitle: {
    fontSize: 14,
    color: '#9ca3af',
  },
  authForm: {
    paddingHorizontal: 24,
  },
  inputContainer: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: '#0f172a',
    borderRadius: 12,
    borderWidth: 1,
    borderColor: '#1e3a5f',
    marginBottom: 16,
    paddingHorizontal: 16,
  },
  inputIcon: {
    marginRight: 12,
  },
  input: {
    flex: 1,
    height: 52,
    color: '#ffffff',
    fontSize: 16,
  },
  submitButton: {
    backgroundColor: '#ffc107',
    borderRadius: 12,
    paddingVertical: 16,
    alignItems: 'center',
    marginTop: 8,
  },
  submitButtonText: {
    color: '#0a1628',
    fontSize: 16,
    fontWeight: 'bold',
  },
  switchModeButton: {
    alignItems: 'center',
    paddingVertical: 16,
  },
  switchModeText: {
    color: '#ffc107',
    fontSize: 14,
  },
  guestInfo: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    backgroundColor: '#0f172a',
    borderRadius: 12,
    padding: 16,
    marginHorizontal: 24,
    marginTop: 24,
    marginBottom: 32,
    gap: 12,
    borderWidth: 1,
    borderColor: '#1e3a5f',
  },
  guestInfoText: {
    flex: 1,
    color: '#9ca3af',
    fontSize: 13,
    lineHeight: 18,
  },
});
