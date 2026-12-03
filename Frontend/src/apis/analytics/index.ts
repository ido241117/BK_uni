import { queryMethod } from '@/config/query-method';
import type { AnalyticsResult } from '@/types';

/** Chỉ số học tập của tài khoản đang đăng nhập (chỉ đọc). */
export const getMyAnalytics = () => queryMethod.get<AnalyticsResult>('/analytics/me');
