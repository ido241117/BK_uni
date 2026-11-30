import type { OutlineComponentKey, OutlineText } from '@/types';

/**
 * Định dạng trong văn bản đề cương (do converter của Scraper sinh từ HTML myBK):
 * `**đậm**`, `*nghiêng*`, `***đậm nghiêng***`. Dấu mở dính chữ phía sau, dấu đóng dính chữ phía trước; ngay
 * bên ngoài dấu không được là chữ, số hay dấu sao; không vắt qua xuống dòng. Nhờ vậy gạch đầu dòng
 * "* Nội dung" và phép nhân "20%*điểm + 30%*điểm" giữ nguyên là chữ. Converter tuân theo cùng quy tắc (`GLUED`).
 */
export const OUTLINE_MARK = /(?<![\p{L}\p{N}*\\])(\*{1,3})(?=[^\s*])([^\n]*?[^\s*])\1(?![\p{L}\p{N}*])/gmu;

/** Bỏ dấu định dạng, còn chữ thuần. */
export const stripMarks = (text: string): string =>
    text.replace(OUTLINE_MARK, (_whole, _mark: string, inner: string) => stripMarks(inner));

export type OutlineLang = 'vi' | 'en';

/** Văn bản theo ngôn ngữ đang chọn, giữ dấu đậm/nghiêng (hiển thị bằng `RichText`); thiếu thì dùng ngôn ngữ còn lại. */
export const pickRichText = (text: OutlineText | undefined, lang: OutlineLang): string | null => {
    if (!text) return null;
    return text[lang] ?? text[lang === 'vi' ? 'en' : 'vi'] ?? null;
};

/** Như `pickRichText` nhưng bỏ dấu định dạng: chữ thuần cho tooltip, thẻ, khóa, so sánh. */
export const pickText = (text: OutlineText | undefined, lang: OutlineLang): string | null => {
    const value = pickRichText(text, lang);
    return value === null ? null : stripMarks(value);
};

export const COMPONENT_LABEL: Record<OutlineComponentKey, string> = {
    theory: 'Lý thuyết',
    exercise: 'Bài tập / thực hành',
    lab: 'Thí nghiệm',
    assignment: 'Bài tập lớn / tiểu luận',
    project: 'Đồ án',
    thesis: 'Luận văn',
    thesis_proposal: 'Tiểu luận TN / đề cương LV',
    internship: 'Thực tập ngoài trường',
    field_trip: 'Tham quan',
    self_study: 'Tự học',
    other: 'Khác',
    midterm: 'Kiểm tra giữa kỳ',
    final_exam: 'Thi cuối kỳ',
    theory_other: 'Lý thuyết khác',
};

export const KNOWLEDGE_BLOCK_LABEL: Record<string, string> = {
    general: 'Giáo dục đại cương',
    professional: 'Giáo dục chuyên nghiệp',
    foundation: 'Cơ sở ngành',
    major: 'Ngành',
    specialization: 'Chuyên ngành',
    graduation: 'Tốt nghiệp',
};

export const FRAMEWORK_LABEL: Record<string, string> = {
    LO: 'Chuẩn đầu ra môn học (LO)',
    CDIO: 'Theo CDIO',
    ABET: 'Theo ABET',
};

/** Thứ tự hiển thị thành phần trong các bảng phân bổ. */
export const COMPONENT_ORDER: OutlineComponentKey[] = [
    'theory', 'exercise', 'lab', 'assignment', 'project', 'thesis', 'thesis_proposal', 'internship', 'field_trip',
    'self_study', 'midterm', 'final_exam', 'theory_other', 'other',
];
