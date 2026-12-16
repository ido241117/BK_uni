import useAuthStore from '@/stores/auth';
import type { UserRole } from '@/types';

/** Tài khoản đang đăng nhập (null khi chưa đăng nhập). */
export const useCurrentUser = () => useAuthStore(state => state.account);

export const useCurrentRole = (): UserRole | null => useAuthStore(state => state.account?.role ?? null);
