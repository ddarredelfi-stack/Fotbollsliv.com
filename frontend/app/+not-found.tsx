import React from 'react';
import { View, Text, StyleSheet, TouchableOpacity } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { router } from 'expo-router';

export default function NotFoundScreen() {
  return (
    <View style={styles.container}>
      <Ionicons name="football-outline" size={48} color="#ffc107" />
      <Text style={styles.title}>Sidan finns inte</Text>
      <Text style={styles.text}>Länken kan vara gammal eller felstavad.</Text>
      <TouchableOpacity style={styles.button} onPress={() => router.replace('/')} testID="not-found-home-btn">
        <Text style={styles.buttonText}>Till startsidan</Text>
      </TouchableOpacity>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#0a1628', alignItems: 'center', justifyContent: 'center', padding: 32, gap: 12 },
  title: { color: '#fff', fontSize: 22, fontWeight: 'bold' },
  text: { color: '#9ca3af', fontSize: 15, textAlign: 'center' },
  button: { backgroundColor: '#ffc107', paddingHorizontal: 20, paddingVertical: 12, borderRadius: 8, marginTop: 12 },
  buttonText: { color: '#0a1628', fontSize: 14, fontWeight: 'bold' },
});
