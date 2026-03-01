import React, { useState } from 'react';
import {
  View,
  Text,
  StyleSheet,
  ScrollView,
  TouchableOpacity,
  TextInput,
  ActivityIndicator,
  Alert,
  Platform,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { Ionicons } from '@expo/vector-icons';
import { router } from 'expo-router';
import axios from 'axios';
import { API_BASE } from '../lib/config';

export default function LoginScreen() {
  const [isLogin, setIsLogin] = useState(true);
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [username, setUsername] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const showAlert = (title: string, message: string) => {
    if (Platform.OS === 'web') {
      window.alert(`${title}: ${message}`);
    } else {
      Alert.alert(title, message);
    }
  };

  const handleSubmit = async () => {
    setError('');
    setSuccess('');

    if (!email || !password) {
      setError('Fyll i alla fält');
      return;
    }

    setLoading(true);
    try {
      if (isLogin) {
        const res = await axios.post(`${API_BASE}/auth/login`, { email, password });
        setSuccess(`Välkommen tillbaka, ${res.data.user?.username || res.data.user?.email}!`);
        showAlert('Inloggad', 'Du är nu inloggad!');
      } else {
        const res = await axios.post(`${API_BASE}/auth/register`, { email, password, name: username });
        setSuccess('Konto skapat! Du kan nu logga in.');
        setIsLogin(true);
        setPassword('');
      }
    } catch (err: any) {
      const detail = err?.response?.data?.detail || 'Något gick fel. Försök igen.';
      setError(detail);
    } finally {
      setLoading(false);
    }
  };

  return (
    <SafeAreaView style={styles.container} edges={['top']}>
      <ScrollView style={styles.scrollView} showsVerticalScrollIndicator={false}>
        <View style={styles.header}>
          <TouchableOpacity style={styles.backButton} onPress={() => router.back()} data-testid="login-back-btn">
            <Ionicons name="arrow-back" size={22} color="#fff" />
          </TouchableOpacity>
          <View>
            <Text style={styles.headerTitle}>{isLogin ? 'Logga in' : 'Skapa konto'}</Text>
            <Text style={styles.headerSub}>Fotbollsliv Stats</Text>
          </View>
        </View>

        {/* Toggle tabs */}
        <View style={styles.toggleRow}>
          <TouchableOpacity
            style={[styles.toggleBtn, isLogin && styles.toggleBtnActive]}
            onPress={() => { setIsLogin(true); setError(''); setSuccess(''); }}
            data-testid="login-tab"
          >
            <Text style={[styles.toggleText, isLogin && styles.toggleTextActive]}>Logga in</Text>
          </TouchableOpacity>
          <TouchableOpacity
            style={[styles.toggleBtn, !isLogin && styles.toggleBtnActive]}
            onPress={() => { setIsLogin(false); setError(''); setSuccess(''); }}
            data-testid="register-tab"
          >
            <Text style={[styles.toggleText, !isLogin && styles.toggleTextActive]}>Registrera</Text>
          </TouchableOpacity>
        </View>

        <View style={styles.formCard}>
          {!isLogin && (
            <View style={styles.inputGroup}>
              <Text style={styles.inputLabel}>Namn</Text>
              <View style={styles.inputRow}>
                <Ionicons name="person-outline" size={18} color="#6b7280" />
                <TextInput
                  style={styles.input}
                  placeholder="Ditt namn"
                  placeholderTextColor="#6b7280"
                  value={username}
                  onChangeText={setUsername}
                  autoCapitalize="none"
                  data-testid="username-input"
                />
              </View>
            </View>
          )}

          <View style={styles.inputGroup}>
            <Text style={styles.inputLabel}>E-post</Text>
            <View style={styles.inputRow}>
              <Ionicons name="mail-outline" size={18} color="#6b7280" />
              <TextInput
                style={styles.input}
                placeholder="din@email.com"
                placeholderTextColor="#6b7280"
                value={email}
                onChangeText={setEmail}
                keyboardType="email-address"
                autoCapitalize="none"
                data-testid="email-input"
              />
            </View>
          </View>

          <View style={styles.inputGroup}>
            <Text style={styles.inputLabel}>Lösenord</Text>
            <View style={styles.inputRow}>
              <Ionicons name="lock-closed-outline" size={18} color="#6b7280" />
              <TextInput
                style={styles.input}
                placeholder="Ditt lösenord"
                placeholderTextColor="#6b7280"
                value={password}
                onChangeText={setPassword}
                secureTextEntry
                data-testid="password-input"
              />
            </View>
          </View>

          {error ? (
            <View style={styles.errorBox}>
              <Ionicons name="alert-circle" size={16} color="#ef4444" />
              <Text style={styles.errorText}>{error}</Text>
            </View>
          ) : null}

          {success ? (
            <View style={styles.successBox}>
              <Ionicons name="checkmark-circle" size={16} color="#10b981" />
              <Text style={styles.successText}>{success}</Text>
            </View>
          ) : null}

          <TouchableOpacity
            style={[styles.submitBtn, loading && styles.submitBtnDisabled]}
            onPress={handleSubmit}
            disabled={loading}
            data-testid="submit-btn"
          >
            {loading ? (
              <ActivityIndicator size="small" color="#0a1628" />
            ) : (
              <Text style={styles.submitText}>{isLogin ? 'Logga in' : 'Skapa konto'}</Text>
            )}
          </TouchableOpacity>
        </View>

        <View style={{ height: 40 }} />
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#0a1628' },
  scrollView: { flex: 1 },
  header: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingHorizontal: 16,
    paddingTop: 16,
    paddingBottom: 20,
    gap: 14,
  },
  backButton: {
    width: 40,
    height: 40,
    borderRadius: 10,
    backgroundColor: '#1e3a5f',
    alignItems: 'center',
    justifyContent: 'center',
  },
  headerTitle: { color: '#fff', fontSize: 22, fontWeight: 'bold' },
  headerSub: { color: '#9ca3af', fontSize: 13 },
  toggleRow: {
    flexDirection: 'row',
    marginHorizontal: 16,
    marginBottom: 20,
    backgroundColor: '#0f172a',
    borderRadius: 10,
    padding: 4,
  },
  toggleBtn: {
    flex: 1,
    paddingVertical: 10,
    borderRadius: 8,
    alignItems: 'center',
  },
  toggleBtnActive: { backgroundColor: '#1e3a5f' },
  toggleText: { color: '#6b7280', fontSize: 14, fontWeight: '600' },
  toggleTextActive: { color: '#ffc107' },
  formCard: {
    marginHorizontal: 16,
    backgroundColor: '#0f172a',
    borderRadius: 14,
    padding: 20,
    borderWidth: 1,
    borderColor: '#1e3a5f',
  },
  inputGroup: { marginBottom: 18 },
  inputLabel: { color: '#9ca3af', fontSize: 12, marginBottom: 8 },
  inputRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    backgroundColor: '#1e293b',
    borderRadius: 10,
    paddingHorizontal: 14,
  },
  input: { flex: 1, color: '#fff', fontSize: 14, paddingVertical: 12 },
  errorBox: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    backgroundColor: '#1f1215',
    borderRadius: 8,
    padding: 12,
    marginBottom: 16,
    borderWidth: 1,
    borderColor: '#7f1d1d',
  },
  errorText: { color: '#ef4444', fontSize: 13, flex: 1 },
  successBox: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    backgroundColor: '#0a2217',
    borderRadius: 8,
    padding: 12,
    marginBottom: 16,
    borderWidth: 1,
    borderColor: '#065f46',
  },
  successText: { color: '#10b981', fontSize: 13, flex: 1 },
  submitBtn: {
    backgroundColor: '#ffc107',
    borderRadius: 10,
    paddingVertical: 14,
    alignItems: 'center',
  },
  submitBtnDisabled: { opacity: 0.6 },
  submitText: { color: '#0a1628', fontSize: 15, fontWeight: 'bold' },
});
