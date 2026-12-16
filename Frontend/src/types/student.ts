import type { BaseRecord } from './common';
import type { CourseSummary } from './course';

export const STUDENT_COURSE_STATUS = {
    NOT_STARTED: 'not-started',
    IN_PROGRESS: 'in-progress',
    COMPLETED: 'completed',
    /** Đã học nhưng không đạt: vẫn thỏa điều kiện học trước (HT). */
    FAILED: 'failed',
} as const;

export type StudentCourseStatus = (typeof STUDENT_COURSE_STATUS)[keyof typeof STUDENT_COURSE_STATUS];

export const STUDENT_COURSE_STATUS_LABEL: Record<StudentCourseStatus, string> = {
    'not-started': 'Chưa học',
    'in-progress': 'Đang học',
    completed: 'Đã hoàn thành',
    // Nhập PDF ghi mọi "--" là Chưa học; ai rớt tự đổi ở Hiệu chỉnh.
    failed: 'Trượt môn',
};

/** Màu Tag của từng trạng thái, dùng chung cho mọi bảng/trang. */
export const STUDENT_COURSE_STATUS_COLOR: Record<StudentCourseStatus, string> = {
    'not-started': 'default',
    'in-progress': 'blue',
    completed: 'green',
    failed: 'red',
};

export interface StudentProfile {
    user_id: string;
    curriculum_id: string;
    specialization_id: string | null;
    current_semester: string | null;
}

export interface StudentProfilePayload {
    curriculum_id?: string;
    specialization_id?: string | null;
    current_semester?: string | null;
}

/** Một môn của sinh viên: nguồn duy nhất về tiến độ (trang Môn học, Gợi ý, bộ giải). */
export interface StudentCourse extends BaseRecord {
    user_id: string;
    course_id: string;
    status: StudentCourseStatus;
    course: CourseSummary;
    /** Ghi chú riêng của sinh viên. */
    note?: string | null;
    /** Khối sinh viên chọn để tính môn vào (null = theo chương trình); khối Bắt buộc dùng `counted_as_required`. */
    counted_group_id?: string | null;
    counted_as_required?: boolean;
    /** Điểm hệ 10 và điểm chữ như myBK ghi (lấy khi nhập file). */
    score?: string | null;
    letter_grade?: string | null;
    /** Đã từng đạt: môn này đang học là học cải thiện. */
    passed_before?: boolean;
}

