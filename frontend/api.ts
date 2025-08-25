const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:5000/api';

// Types
export interface User {
  id: string;
  email: string;
  first_name: string;
  last_name: string;
  role: string;
  company_id: string;
  is_active: boolean;
  created_at: string;
}

export interface Company {
  id: string;
  name: string;
  subscription_plan: string;
  subscription_status: string;
  max_employees: number;
  created_at: string;
}

export interface Employee {
  id: string;
  nickname: string;
  is_active: boolean;
  custom_instructions: string;
  defined_employee: {
    id: string;
    name: string;
    specialization: string;
    description: string;
    base_prompt: string;
  };
  created_at: string;
}

export interface Conversation {
  id: string;
  title: string;
  status: string;
  created_at: string;
  updated_at: string;
  message_count: number;
}

export interface Message {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  created_at: string;
  metadata?: any;
}

export interface SupportTicket {
  id: string;
  title: string;
  description: string;
  status: string;
  priority: string;
  category: string;
  ai_response?: string;
  human_response?: string;
  created_at: string;
  updated_at?: string;
}

export interface HealthScore {
  overall_score: number;
  usage_score: number;
  quality_score: number;
  engagement_score: number;
  efficiency_score: number;
  metrics: {
    total_messages: number;
    avg_daily_messages: number;
    error_rate: number;
    engagement_rate: number;
    avg_cost_per_message: number;
    active_users: number;
    total_users: number;
  };
}

// API Client Class
class ApiClient {
  private token: string | null = null;

  constructor() {
    if (typeof window !== 'undefined') {
      this.token = localStorage.getItem('auth_token');
    }
  }

  setToken(token: string) {
    this.token = token;
    if (typeof window !== 'undefined') {
      localStorage.setItem('auth_token', token);
    }
  }

  clearToken() {
    this.token = null;
    if (typeof window !== 'undefined') {
      localStorage.removeItem('auth_token');
    }
  }

  private async request(endpoint: string, options: RequestInit = {}) {
    const url = `${API_BASE_URL}${endpoint}`;
    
    const headers: HeadersInit = {
      'Content-Type': 'application/json',
      ...options.headers,
    };

    if (this.token) {
      headers.Authorization = `Bearer ${this.token}`;
    }

    const response = await fetch(url, {
      ...options,
      headers,
    });

    if (!response.ok) {
      const error = await response.json().catch(() => ({ error: 'Network error' }));
      throw new Error(error.error || `HTTP ${response.status}`);
    }

    return response.json();
  }

  // Auth endpoints
  async login(email: string, password: string) {
    const response = await this.request('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    });
    
    if (response.access_token) {
      this.setToken(response.access_token);
    }
    
    return response;
  }

  async register(userData: {
    email: string;
    password: string;
    first_name: string;
    last_name: string;
    company_name: string;
  }) {
    return this.request('/auth/register', {
      method: 'POST',
      body: JSON.stringify(userData),
    });
  }

  async logout() {
    this.clearToken();
    return { success: true };
  }

  async getCurrentUser(): Promise<User> {
    return this.request('/auth/me');
  }

  // Company endpoints
  async getCompany(): Promise<Company> {
    return this.request('/companies/profile');
  }

  async updateCompany(data: Partial<Company>) {
    return this.request('/companies/profile', {
      method: 'PUT',
      body: JSON.stringify(data),
    });
  }

  // Employee endpoints
  async getEmployees(): Promise<Employee[]> {
    const response = await this.request('/employees');
    return response.employees || [];
  }

  async createEmployee(data: {
    defined_employee_id: string;
    nickname?: string;
    custom_instructions?: string;
  }) {
    return this.request('/employees', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async updateEmployee(employeeId: string, data: Partial<Employee>) {
    return this.request(`/employees/${employeeId}`, {
      method: 'PUT',
      body: JSON.stringify(data),
    });
  }

  async deleteEmployee(employeeId: string) {
    return this.request(`/employees/${employeeId}`, {
      method: 'DELETE',
    });
  }

  async getDefinedEmployees() {
    return this.request('/employees/defined');
  }

  // Conversation endpoints
  async getConversations(): Promise<Conversation[]> {
    const response = await this.request('/conversations');
    return response.conversations || [];
  }

  async createConversation(employeeId: string, title?: string) {
    return this.request('/conversations', {
      method: 'POST',
      body: JSON.stringify({
        company_employee_id: employeeId,
        title: title || 'New Conversation',
      }),
    });
  }

  async getConversation(conversationId: string) {
    return this.request(`/conversations/${conversationId}`);
  }

  async sendMessage(conversationId: string, message: string) {
    return this.request(`/conversations/${conversationId}/messages`, {
      method: 'POST',
      body: JSON.stringify({ message }),
    });
  }

  async getMessages(conversationId: string): Promise<Message[]> {
    const response = await this.request(`/conversations/${conversationId}/messages`);
    return response.messages || [];
  }

  // Analytics endpoints
  async getAnalyticsDashboard(startDate?: string, endDate?: string) {
    const params = new URLSearchParams();
    if (startDate) params.append('start_date', startDate);
    if (endDate) params.append('end_date', endDate);
    
    const query = params.toString() ? `?${params.toString()}` : '';
    return this.request(`/analytics/dashboard${query}`);
  }

  async getEmployeePerformance(employeeId: string, startDate?: string, endDate?: string) {
    const params = new URLSearchParams();
    if (startDate) params.append('start_date', startDate);
    if (endDate) params.append('end_date', endDate);
    
    const query = params.toString() ? `?${params.toString()}` : '';
    return this.request(`/analytics/employee/${employeeId}/performance${query}`);
  }

  async getCostAnalysis(startDate?: string, endDate?: string) {
    const params = new URLSearchParams();
    if (startDate) params.append('start_date', startDate);
    if (endDate) params.append('end_date', endDate);
    
    const query = params.toString() ? `?${params.toString()}` : '';
    return this.request(`/analytics/cost-analysis${query}`);
  }

  async getUserActivity(startDate?: string, endDate?: string) {
    const params = new URLSearchParams();
    if (startDate) params.append('start_date', startDate);
    if (endDate) params.append('end_date', endDate);
    
    const query = params.toString() ? `?${params.toString()}` : '';
    return this.request(`/analytics/user-activity${query}`);
  }

  // Support endpoints
  async getHealthCheck(): Promise<HealthScore> {
    const response = await this.request('/support/health-check');
    return response.health_score;
  }

  async getSupportTickets(params?: {
    status?: string;
    category?: string;
    priority?: string;
    page?: number;
    per_page?: number;
  }): Promise<{ tickets: SupportTicket[]; pagination: any }> {
    const searchParams = new URLSearchParams();
    if (params) {
      Object.entries(params).forEach(([key, value]) => {
        if (value !== undefined) {
          searchParams.append(key, value.toString());
        }
      });
    }
    
    const query = searchParams.toString() ? `?${searchParams.toString()}` : '';
    return this.request(`/support/tickets${query}`);
  }

  async createSupportTicket(data: {
    title: string;
    description: string;
    priority?: string;
    category?: string;
  }) {
    return this.request('/support/tickets', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async updateSupportTicket(ticketId: string, data: {
    status?: string;
    priority?: string;
    human_response?: string;
  }) {
    return this.request(`/support/tickets/${ticketId}`, {
      method: 'PUT',
      body: JSON.stringify(data),
    });
  }

  async chatWithSupport(message: string, conversationHistory?: any[]) {
    return this.request('/support/chat', {
      method: 'POST',
      body: JSON.stringify({
        message,
        conversation_history: conversationHistory || [],
      }),
    });
  }

  async getSupportAlerts() {
    return this.request('/support/alerts');
  }

  async submitSupportFeedback(rating: number, feedback: string, ticketId?: string) {
    return this.request('/support/feedback', {
      method: 'POST',
      body: JSON.stringify({
        rating,
        feedback,
        ticket_id: ticketId,
      }),
    });
  }

  // Affiliate endpoints
  async getAffiliateStats() {
    return this.request('/affiliates/stats');
  }

  async getAffiliateCommissions(page?: number, per_page?: number) {
    const params = new URLSearchParams();
    if (page) params.append('page', page.toString());
    if (per_page) params.append('per_page', per_page.toString());
    
    const query = params.toString() ? `?${params.toString()}` : '';
    return this.request(`/affiliates/commissions${query}`);
  }

  async getAffiliateReferrals(page?: number, per_page?: number) {
    const params = new URLSearchParams();
    if (page) params.append('page', page.toString());
    if (per_page) params.append('per_page', per_page.toString());
    
    const query = params.toString() ? `?${params.toString()}` : '';
    return this.request(`/affiliates/referrals${query}`);
  }

  async generateAffiliateLink(campaign?: string) {
    return this.request('/affiliates/generate-link', {
      method: 'POST',
      body: JSON.stringify({ campaign }),
    });
  }

  // Admin endpoints (for super admins)
  async getAllCompanies(page?: number, per_page?: number) {
    const params = new URLSearchParams();
    if (page) params.append('page', page.toString());
    if (per_page) params.append('per_page', per_page.toString());
    
    const query = params.toString() ? `?${params.toString()}` : '';
    return this.request(`/admin/companies${query}`);
  }

  async getSystemStats() {
    return this.request('/admin/stats');
  }

  async updateSystemSettings(settings: any) {
    return this.request('/admin/settings', {
      method: 'PUT',
      body: JSON.stringify(settings),
    });
  }
}

// Export singleton instance
export const api = new ApiClient();

// Export utility functions
export const formatDate = (dateString: string) => {
  return new Date(dateString).toLocaleDateString();
};

export const formatDateTime = (dateString: string) => {
  return new Date(dateString).toLocaleString();
};

export const formatCurrency = (amount: number) => {
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: 'USD',
  }).format(amount);
};

export const formatNumber = (num: number) => {
  return new Intl.NumberFormat('en-US').format(num);
};

