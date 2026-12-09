import { apiClient, buildQuery } from './apiClient';
import { Notification, NotificationPage, NotificationType } from '@/types';

export interface NotificationFilters {
  page?: number;
  size?: number;
  type?: NotificationType;
  readStatus?: 'ALL' | 'UNREAD' | 'READ';
}

export const notificationService = {
  async getNotifications(filters: NotificationFilters = {}): Promise<NotificationPage> {
    return apiClient.get<NotificationPage>(`/api/notifications?${buildQuery(filters)}`);
  },

  async getUnreadCount(): Promise<{ count: number }> {
    return apiClient.get<{ count: number }>('/api/notifications/unread-count');
  },

  async markRead(notificationId: string): Promise<void> {
    await apiClient.patch(`/api/notifications/${notificationId}/read`);
  },

  async markAllRead(): Promise<void> {
    await apiClient.patch('/api/notifications/read-all');
  },

  async getNotification(notificationId: string): Promise<Notification> {
    return apiClient.get<Notification>(`/api/notifications/${notificationId}`);
  },
};