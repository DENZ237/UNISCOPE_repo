export interface User {
  user_id: string;
  full_name: string;
  email: string;
  picture?: string;
  auth_provider: string;
  created_at: string;
}

export interface Faculty {
  faculty_id: string;
  name: string;
  description?: string;
}

export interface Department {
  department_id: string;
  faculty_id: string;
  name: string;
  description?: string;
}

export interface Book {
  book_id: string;
  title: string;
  author: string;
  description?: string;
  department_id: string;
  is_free: boolean;
  price: number;
  cover_image?: string;
  document_url?: string;
  created_at: string;
}

export interface Course {
  course_id: string;
  title: string;
  description: string;
  department_id: string;
  created_at: string;
}

export interface PassQuestion {
  question_id: string;
  course_id: string;
  year: number;
  title: string;
  questions: string[];
  created_at: string;
}

export interface CampusReport {
  report_id: string;
  user_id: string;
  title: string;
  description: string;
  category: string;
  location_lat?: number;
  location_lng?: number;
  location_name?: string;
  images: string[];
  status: string;
  created_at: string;
}

export interface CloudFile {
  file_id: string;
  user_id: string;
  filename: string;
  file_type: string;
  file_size: number;
  file_data: string;
  folder: string;
  created_at: string;
}

export interface AIChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  timestamp: string;
}


