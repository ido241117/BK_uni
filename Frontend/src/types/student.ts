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
    // Người duyệt 22/11 (Q3): nhãn vui "Đã học nhưng gãy"; TRƯỚC KHI RA HỘI ĐỒNG đổi thành "Trượt môn".
    // Nhập PDF ghi mọi "--" là Chưa học; ai rớt tự đổi ở Hiệu chỉnh.
    failed: 'Đã học nhưng gãy',
};

/** Màu Tag của từng trạng thái, dùng chung cho mọi bảng/trang. */
export const STUDENT_COURSE_STATUS_COLOR: Record<StudentCourseStatus, string> = {
    'not-started': 'default',
    'in-progress': 'blue',
    completed: 'green',
    failed: 'red',
};

export const STUDENT_REGULATION_STATUS = {
    NOT_STARTED: 'not-started',
    COMPLETED: 'completed',
} as const;

export type StudentRegulationStatus = (typeof STUDENT_REGULATION_STATUS)[keyof typeof STUDENT_REGULATION_STATUS];

export const STUDENT_REGULATION_STATUS_LABEL: Record<StudentRegulationStatus, string> = {
    'not-started': 'Chưa đạt',
    completed: 'Đã đạt',
};

export interface StudentProfile extends BaseRecord {
    user_id: string;
    full_name: string | null;
    student_number: string | null;
    phone: string | null;
    birth_date: string | null;
    admission_year: number | null;
    address: string | null;
    curriculum_id: string | null;
    credit_target: number | null;
    /** Chuyên ngành muốn hướng tới (không bắt buộc), thuộc `curriculum_id`. */
    target_specialization_id?: string | null;
}

/** Mọi trường đều tùy chọn; gửi `null` để xoá giá trị. */
export interface StudentProfilePayload {
    full_name?: string | null;
    student_number?: string | null;
    phone?: string | null;
    birth_date?: string | null;
    admission_year?: number | null;
    address?: string | null;
    curriculum_id?: string | null;
    credit_target?: number | null;
}

/** Một môn của sinh viên: nguồn duy nhất về tiến độ (trang Môn học, Gợi ý, bộ giải). */
export interface StudentCourse extends BaseRecord {
    user_id: string;
    course_id: string;
    status: StudentCourseStatus;
    course: CourseSummary;
    /** Ghi chú riêng của sinh viên. */
    note?: string | null;
    /** T46: khối sinh viên chọn để tính môn vào (null = theo chương trình); khối Bắt buộc dùng `counted_as_required`. */
    counted_group_id?: string | null;
    counted_as_required?: boolean;
    /** Điểm hệ 10 và điểm chữ như myBK ghi (lấy khi nhập file). */
    score?: string | null;
    letter_grade?: string | null;
    /** Đã từng đạt: môn này đang học là học cải thiện. */
    passed_before?: boolean;
}

export interface StudentRegulationStatusRecord extends BaseRecord {
    user_id: string;
    regulation_id: string;
    status: StudentRegulationStatus;
}
