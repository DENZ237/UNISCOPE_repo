import React, { useState, useEffect } from 'react';
import {
  View,
  Text,
  StyleSheet,
  ScrollView,
  TouchableOpacity,
  Modal,
  FlatList,
  Alert,
  TextInput,
  ActivityIndicator,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { Ionicons } from '@expo/vector-icons';
import { libraryAPI, paymentAPI } from '../../src/services/api';
import { Faculty, Department, Book } from '../../src/types';

export default function LibraryScreen() {
  const [faculties, setFaculties] = useState<Faculty[]>([]);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [books, setBooks] = useState<Book[]>([]);
  const [selectedFaculty, setSelectedFaculty] = useState<Faculty | null>(null);
  const [selectedDepartment, setSelectedDepartment] = useState<Department | null>(null);
  const [showFacultyPicker, setShowFacultyPicker] = useState(false);
  const [showDepartmentPicker, setShowDepartmentPicker] = useState(false);
  const [showPaymentModal, setShowPaymentModal] = useState(false);
  const [selectedBook, setSelectedBook] = useState<Book | null>(null);
  const [phoneNumber, setPhoneNumber] = useState('');
  const [purchasedBooks, setPurchasedBooks] = useState<string[]>([]);
  const [loading, setLoading] = useState(false);
  const [paymentLoading, setPaymentLoading] = useState(false);

  useEffect(() => {
    loadFaculties();
    loadPurchasedBooks();
  }, []);

  const loadFaculties = async () => {
    try {
      const response = await libraryAPI.getFaculties();
      setFaculties(response.data);
    } catch (error) {
      console.error('Error loading faculties:', error);
    }
  };

  const loadPurchasedBooks = async () => {
    try {
      const response = await paymentAPI.getPurchasedBooks();
      setPurchasedBooks(response.data.purchased_book_ids || []);
    } catch (error) {
      console.error('Error loading purchased books:', error);
    }
  };

  const loadDepartments = async (facultyId: string) => {
    try {
      const response = await libraryAPI.getDepartments(facultyId);
      setDepartments(response.data);
    } catch (error) {
      console.error('Error loading departments:', error);
    }
  };

  const loadBooks = async (departmentId: string) => {
    setLoading(true);
    try {
      const response = await libraryAPI.getBooks(departmentId);
      setBooks(response.data);
    } catch (error) {
      console.error('Error loading books:', error);
    } finally {
      setLoading(false);
    }
  };

  const handleFacultySelect = (faculty: Faculty) => {
    setSelectedFaculty(faculty);
    setSelectedDepartment(null);
    setBooks([]);
    setShowFacultyPicker(false);
    loadDepartments(faculty.faculty_id);
  };

  const handleDepartmentSelect = (department: Department) => {
    setSelectedDepartment(department);
    setShowDepartmentPicker(false);
    loadBooks(department.department_id);
  };

  const handleBookPress = (book: Book) => {
    if (book.is_free || purchasedBooks.includes(book.book_id)) {
      Alert.alert('Success', `Opening "${book.title}"...`);
    } else {
      setSelectedBook(book);
      setShowPaymentModal(true);
    }
  };

  const handlePayment = async () => {
    if (!selectedBook || !phoneNumber) {
      Alert.alert('Error', 'Please enter your phone number');
      return;
    }

    if (phoneNumber.length < 9) {
      Alert.alert('Error', 'Please enter a valid phone number');
      return;
    }

    setPaymentLoading(true);
    try {
      const response = await paymentAPI.processMTN({
        book_id: selectedBook.book_id,
        phone_number: phoneNumber,
        amount: selectedBook.price,
      });

      Alert.alert('Payment Successful', response.data.message);
      setPurchasedBooks([...purchasedBooks, selectedBook.book_id]);
      setShowPaymentModal(false);
      setPhoneNumber('');
      setSelectedBook(null);
    } catch (error: any) {
      Alert.alert('Payment Failed', error.response?.data?.detail || 'Please try again');
    } finally {
      setPaymentLoading(false);
    }
  };

  const renderBook = ({ item }: { item: Book }) => {
    const isPurchased = purchasedBooks.includes(item.book_id);
    
    return (
      <TouchableOpacity
        style={styles.bookCard}
        onPress={() => handleBookPress(item)}
      >
        <View style={styles.bookCover}>
          <Ionicons name="book" size={40} color="#0D9488" />
        </View>
        <View style={styles.bookInfo}>
          <Text style={styles.bookTitle} numberOfLines={2}>{item.title}</Text>
          <Text style={styles.bookAuthor}>{item.author}</Text>
          {item.description && (
            <Text style={styles.bookDescription} numberOfLines={2}>{item.description}</Text>
          )}
          <View style={styles.bookFooter}>
            {item.is_free || isPurchased ? (
              <View style={styles.freeBadge}>
                <Text style={styles.freeBadgeText}>
                  {isPurchased ? 'PURCHASED' : 'FREE'}
                </Text>
              </View>
            ) : (
              <View style={styles.priceBadge}>
                <Text style={styles.priceText}>{item.price} XAF</Text>
              </View>
            )}
            <Ionicons name="chevron-forward" size={20} color="#9CA3AF" />
          </View>
        </View>
      </TouchableOpacity>
    );
  };

  return (
    <SafeAreaView style={styles.container}>
      {/* Header */}
      <View style={styles.header}>
        <Text style={styles.headerTitle}>Library</Text>
        <Ionicons name="library" size={24} color="#0D9488" />
      </View>

      {/* Dropdowns */}
      <View style={styles.dropdownContainer}>
        {/* Faculty Dropdown */}
        <TouchableOpacity
          style={styles.dropdown}
          onPress={() => setShowFacultyPicker(true)}
        >
          <Text style={selectedFaculty ? styles.dropdownText : styles.dropdownPlaceholder}>
            {selectedFaculty?.name || 'Select Faculty'}
          </Text>
          <Ionicons name="chevron-down" size={20} color="#6B7280" />
        </TouchableOpacity>

        {/* Department Dropdown */}
        <TouchableOpacity
          style={[styles.dropdown, !selectedFaculty && styles.dropdownDisabled]}
          onPress={() => selectedFaculty && setShowDepartmentPicker(true)}
          disabled={!selectedFaculty}
        >
          <Text style={selectedDepartment ? styles.dropdownText : styles.dropdownPlaceholder}>
            {selectedDepartment?.name || 'Select Department'}
          </Text>
          <Ionicons name="chevron-down" size={20} color="#6B7280" />
        </TouchableOpacity>
      </View>

      {/* Books List */}
      {loading ? (
        <View style={styles.loadingContainer}>
          <ActivityIndicator size="large" color="#0D9488" />
        </View>
      ) : books.length > 0 ? (
        <FlatList
          data={books}
          keyExtractor={(item) => item.book_id}
          renderItem={renderBook}
          contentContainerStyle={styles.booksList}
          showsVerticalScrollIndicator={false}
        />
      ) : (
        <View style={styles.emptyState}>
          <Ionicons name="book-outline" size={64} color="#D1D5DB" />
          <Text style={styles.emptyStateText}>
            {selectedDepartment
              ? 'No books found in this department'
              : 'Select a faculty and department to view books'}
          </Text>
        </View>
      )}

      {/* Faculty Picker Modal */}
      <Modal
        visible={showFacultyPicker}
        transparent
        animationType="slide"
      >
        <View style={styles.modalOverlay}>
          <View style={styles.modalContent}>
            <View style={styles.modalHeader}>
              <Text style={styles.modalTitle}>Select Faculty</Text>
              <TouchableOpacity onPress={() => setShowFacultyPicker(false)}>
                <Ionicons name="close" size={24} color="#6B7280" />
              </TouchableOpacity>
            </View>
            <FlatList
              data={faculties}
              keyExtractor={(item) => item.faculty_id}
              renderItem={({ item }) => (
                <TouchableOpacity
                  style={styles.modalItem}
                  onPress={() => handleFacultySelect(item)}
                >
                  <Text style={styles.modalItemText}>{item.name}</Text>
                  {selectedFaculty?.faculty_id === item.faculty_id && (
                    <Ionicons name="checkmark" size={20} color="#0D9488" />
                  )}
                </TouchableOpacity>
              )}
            />
          </View>
        </View>
      </Modal>

      {/* Department Picker Modal */}
      <Modal
        visible={showDepartmentPicker}
        transparent
        animationType="slide"
      >
        <View style={styles.modalOverlay}>
          <View style={styles.modalContent}>
            <View style={styles.modalHeader}>
              <Text style={styles.modalTitle}>Select Department</Text>
              <TouchableOpacity onPress={() => setShowDepartmentPicker(false)}>
                <Ionicons name="close" size={24} color="#6B7280" />
              </TouchableOpacity>
            </View>
            <FlatList
              data={departments}
              keyExtractor={(item) => item.department_id}
              renderItem={({ item }) => (
                <TouchableOpacity
                  style={styles.modalItem}
                  onPress={() => handleDepartmentSelect(item)}
                >
                  <Text style={styles.modalItemText}>{item.name}</Text>
                  {selectedDepartment?.department_id === item.department_id && (
                    <Ionicons name="checkmark" size={20} color="#0D9488" />
                  )}
                </TouchableOpacity>
              )}
            />
          </View>
        </View>
      </Modal>

      {/* Payment Modal */}
      <Modal
        visible={showPaymentModal}
        transparent
        animationType="slide"
      >
        <View style={styles.modalOverlay}>
          <View style={styles.paymentModalContent}>
            <View style={styles.modalHeader}>
              <Text style={styles.modalTitle}>MTN Mobile Money</Text>
              <TouchableOpacity onPress={() => setShowPaymentModal(false)}>
                <Ionicons name="close" size={24} color="#6B7280" />
              </TouchableOpacity>
            </View>

            <View style={styles.paymentInfo}>
              <Text style={styles.paymentBookTitle}>{selectedBook?.title}</Text>
              <Text style={styles.paymentAmount}>{selectedBook?.price} XAF</Text>
            </View>

            <View style={styles.phoneInputContainer}>
              <Text style={styles.inputLabel}>Phone Number</Text>
              <View style={styles.phoneInput}>
                <Text style={styles.countryCode}>+237</Text>
                <TextInput
                  style={styles.phoneTextInput}
                  placeholder="6XX XXX XXX"
                  placeholderTextColor="#9CA3AF"
                  value={phoneNumber}
                  onChangeText={setPhoneNumber}
                  keyboardType="phone-pad"
                  maxLength={9}
                />
              </View>
            </View>

            <View style={styles.paymentNote}>
              <Ionicons name="information-circle" size={20} color="#F59E0B" />
              <Text style={styles.paymentNoteText}>
                (MOCK) You will receive a payment prompt on your phone
              </Text>
            </View>

            <TouchableOpacity
              style={[styles.payButton, paymentLoading && styles.payButtonDisabled]}
              onPress={handlePayment}
              disabled={paymentLoading}
            >
              {paymentLoading ? (
                <ActivityIndicator color="#FFFFFF" />
              ) : (
                <Text style={styles.payButtonText}>Pay Now</Text>
              )}
            </TouchableOpacity>
          </View>
        </View>
      </Modal>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#F9FAFB',
  },
  header: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    paddingHorizontal: 20,
    paddingVertical: 16,
  },
  headerTitle: {
    fontSize: 28,
    fontWeight: 'bold',
    color: '#1F2937',
  },
  dropdownContainer: {
    paddingHorizontal: 20,
    gap: 12,
    marginBottom: 16,
  },
  dropdown: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    backgroundColor: '#FFFFFF',
    paddingHorizontal: 16,
    paddingVertical: 14,
    borderRadius: 12,
    borderWidth: 1,
    borderColor: '#E5E7EB',
  },
  dropdownDisabled: {
    opacity: 0.5,
  },
  dropdownText: {
    fontSize: 16,
    color: '#1F2937',
  },
  dropdownPlaceholder: {
    fontSize: 16,
    color: '#9CA3AF',
  },
  loadingContainer: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
  },
  booksList: {
    paddingHorizontal: 20,
    paddingBottom: 20,
  },
  bookCard: {
    flexDirection: 'row',
    backgroundColor: '#FFFFFF',
    borderRadius: 12,
    padding: 12,
    marginBottom: 12,
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 2 },
    shadowOpacity: 0.05,
    shadowRadius: 4,
    elevation: 2,
  },
  bookCover: {
    width: 80,
    height: 100,
    backgroundColor: '#F0FDFA',
    borderRadius: 8,
    justifyContent: 'center',
    alignItems: 'center',
  },
  bookInfo: {
    flex: 1,
    marginLeft: 12,
    justifyContent: 'space-between',
  },
  bookTitle: {
    fontSize: 16,
    fontWeight: '600',
    color: '#1F2937',
  },
  bookAuthor: {
    fontSize: 14,
    color: '#6B7280',
    marginTop: 4,
  },
  bookDescription: {
    fontSize: 12,
    color: '#9CA3AF',
    marginTop: 4,
  },
  bookFooter: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginTop: 8,
  },
  freeBadge: {
    backgroundColor: '#D1FAE5',
    paddingHorizontal: 8,
    paddingVertical: 4,
    borderRadius: 4,
  },
  freeBadgeText: {
    fontSize: 12,
    fontWeight: '600',
    color: '#10B981',
  },
  priceBadge: {
    backgroundColor: '#F0FDFA',
    paddingHorizontal: 8,
    paddingVertical: 4,
    borderRadius: 4,
  },
  priceText: {
    fontSize: 12,
    fontWeight: '600',
    color: '#0D9488',
  },
  emptyState: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    paddingHorizontal: 40,
  },
  emptyStateText: {
    fontSize: 16,
    color: '#6B7280',
    textAlign: 'center',
    marginTop: 16,
  },
  modalOverlay: {
    flex: 1,
    backgroundColor: 'rgba(0, 0, 0, 0.5)',
    justifyContent: 'flex-end',
  },
  modalContent: {
    backgroundColor: '#FFFFFF',
    borderTopLeftRadius: 24,
    borderTopRightRadius: 24,
    maxHeight: '60%',
  },
  modalHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    paddingHorizontal: 20,
    paddingVertical: 16,
    borderBottomWidth: 1,
    borderBottomColor: '#E5E7EB',
  },
  modalTitle: {
    fontSize: 18,
    fontWeight: '600',
    color: '#1F2937',
  },
  modalItem: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    paddingHorizontal: 20,
    paddingVertical: 16,
    borderBottomWidth: 1,
    borderBottomColor: '#F3F4F6',
  },
  modalItemText: {
    fontSize: 16,
    color: '#1F2937',
  },
  paymentModalContent: {
    backgroundColor: '#FFFFFF',
    borderTopLeftRadius: 24,
    borderTopRightRadius: 24,
    paddingBottom: 40,
  },
  paymentInfo: {
    alignItems: 'center',
    paddingVertical: 24,
    borderBottomWidth: 1,
    borderBottomColor: '#E5E7EB',
  },
  paymentBookTitle: {
    fontSize: 18,
    fontWeight: '600',
    color: '#1F2937',
    marginBottom: 8,
    textAlign: 'center',
    paddingHorizontal: 20,
  },
  paymentAmount: {
    fontSize: 32,
    fontWeight: 'bold',
    color: '#0D9488',
  },
  phoneInputContainer: {
    paddingHorizontal: 20,
    paddingTop: 20,
  },
  inputLabel: {
    fontSize: 14,
    fontWeight: '500',
    color: '#6B7280',
    marginBottom: 8,
  },
  phoneInput: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: '#F3F4F6',
    borderRadius: 12,
    paddingHorizontal: 16,
  },
  countryCode: {
    fontSize: 16,
    fontWeight: '500',
    color: '#1F2937',
    paddingRight: 12,
    borderRightWidth: 1,
    borderRightColor: '#D1D5DB',
  },
  phoneTextInput: {
    flex: 1,
    paddingVertical: 14,
    paddingLeft: 12,
    fontSize: 16,
    color: '#1F2937',
  },
  paymentNote: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingHorizontal: 20,
    paddingTop: 16,
  },
  paymentNoteText: {
    fontSize: 14,
    color: '#F59E0B',
    marginLeft: 8,
    flex: 1,
  },
  payButton: {
    backgroundColor: '#0D9488',
    marginHorizontal: 20,
    marginTop: 24,
    paddingVertical: 16,
    borderRadius: 12,
    alignItems: 'center',
  },
  payButtonDisabled: {
    opacity: 0.7,
  },
  payButtonText: {
    fontSize: 18,
    fontWeight: '600',
    color: '#FFFFFF',
  },
});

