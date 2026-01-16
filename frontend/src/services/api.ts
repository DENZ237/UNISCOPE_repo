import axios from 'axios';
import * as SecureStore from 'expo-secure-store';
import { Platform } from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';

const API_BASE = process.env.EXPO_PUBLIC_BACKEND_URL || '';

const api = axios.create({
  baseURL: `${API_BASE}/api`,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Token storage helpers
const TOKEN_KEY = 'auth_token';

export const getToken = async (): Promise<string | null> => {
  try {
    if (Platform.OS === 'web') {
      return await AsyncStorage.getItem(TOKEN_KEY);
    }
    return await SecureStore.getItemAsync(TOKEN_KEY);
  } catch {
    return null;
  }
};

export const setToken = async (token: string): Promise<void> => {
  try {
    if (Platform.OS === 'web') {
      await AsyncStorage.setItem(TOKEN_KEY, token);
    } else {
      await SecureStore.setItemAsync(TOKEN_KEY, token);
    }
  } catch (e) {
    console.error('Error saving token:', e);
  }
};

export const removeToken = async (): Promise<void> => {
  try {
    if (Platform.OS === 'web') {
      await AsyncStorage.removeItem(TOKEN_KEY);
    } else {
      await SecureStore.deleteItemAsync(TOKEN_KEY);
    }
  } catch (e) {
    console.error('Error removing token:', e);
  }
};

// Add auth token to requests
api.interceptors.request.use(async (config) => {
  const token = await getToken();
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// Auth API
export const authAPI = {
  register: (data: { full_name: string; email: string; password: string }) =>
    api.post('/auth/register', data),
  login: (data: { email: string; password: string }) =>
    api.post('/auth/login', data),
  googleCallback: (session_id: string) =>
    api.post(`/auth/google/callback?session_id=${session_id}`),
  getMe: () => api.get('/auth/me'),
};

// Library API
export const libraryAPI = {
  getFaculties: () => api.get('/faculties'),
  getDepartments: (facultyId: string) => api.get(`/departments/${facultyId}`),
  getBooks: (departmentId: string) => api.get(`/books/${departmentId}`),
  getAllBooks: () => api.get('/books'),
};

// AI API
export const aiAPI = {
  chat: (message: string, context?: string) =>
    api.post('/ai/chat', { message, context }),
  getCourses: (departmentId: string) => api.get(`/courses/${departmentId}`),
  getPassQuestions: (courseId: string) => api.get(`/pass-questions/${courseId}`),
};

// Reports API
export const reportsAPI = {
  create: (data: {
    title: string;
    description: string;
    category: string;
    location_lat?: number;
    location_lng?: number;
    location_name?: string;
    images?: string[];
  }) => api.post('/reports', data),
  getMyReports: () => api.get('/reports'),
  getAllReports: () => api.get('/reports/all'),
};

// Cloud Storage API
export const cloudAPI = {
  upload: (data: {
    filename: string;
    file_type: string;
    file_data: string;
    folder?: string;
  }) => api.post('/cloud/upload', null, { params: data }),
  getFiles: () => api.get('/cloud/files'),
  getFile: (fileId: string) => api.get(`/cloud/files/${fileId}`),
  deleteFile: (fileId: string) => api.delete(`/cloud/files/${fileId}`),
};

// Payment API
export const paymentAPI = {
  processMTN: (data: { book_id: string; phone_number: string; amount: number }) =>
    api.post('/payment/mtn-momo', data),
  getPurchasedBooks: () => api.get('/payment/my-books'),
};

// Seed API
export const seedAPI = {
  seed: () => api.post('/seed'),
};

export default api;


