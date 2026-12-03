import type { AnalyticsResult } from '@/types';

/** Ba trường hợp của trang Phân tích (03/12). Thứ tự xét: chuyên ngành → có điểm → chỉ có môn. */
export type AnalyticsVariant = 'specialization' | 'graded' | 'courses-only';

export const hasGrades = (data: AnalyticsResult) => data.gpa.graded_credits > 0;

/**
 * Đã đạt hoặc đang học ít nhất một môn của khối chuyên ngành. Sinh viên năm 1–2 thường chưa có:
 * khi đó không vào trang chuyên ngành, chỉ hiện một dòng nhắc (`SpecializationHint`).
 */
export const hasSpecializationProgress = (data: AnalyticsResult) =>
    data.specialization.items.some(s => s.completed + s.in_progress > 0);

export const variantOf = (data: AnalyticsResult): AnalyticsVariant => {
    if (hasSpecializationProgress(data)) return 'specialization';
    if (hasGrades(data)) return 'graded';
    return 'courses-only';
};

export const fmt = (n: number | null | undefined, digits = 2) => (n == null ? '—' : n.toFixed(digits));
