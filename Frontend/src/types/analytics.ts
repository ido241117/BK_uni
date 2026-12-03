/** Kết quả `GET /api/analytics/me` (Backend/src/analytics/analytics-compute.ts). */

export type AnalyticsCourseStatus = 'completed' | 'in-progress' | 'failed' | 'not-started';

export interface AnalyticsCourseRef {
    code: string;
    name: string;
    credits: number;
}

export interface AnalyticsHours {
    theory: number;
    lab: number;
    self_study: number;
    other: number;
}

export interface AnalyticsResult {
    curriculum: { code: string; name: string } | null;
    specialization: {
        /** Ngành bắt buộc chọn chuyên ngành. */
        required: boolean;
        /** Rỗng = ngành không chia chuyên ngành. Chuyên ngành mục tiêu đứng đầu. */
        items: {
            code: string;
            name: string;
            is_target: boolean;
            group_name: string | null;
            required_credits: number | null;
            completed: number;
            in_progress: number;
            course_count: number;
            taken: string[];
        }[];
    };
    current_semester: string;
    has_courses: boolean;
    credits: {
        required: number | null;
        completed: number;
        in_progress: number;
        failed: number;
        completed_courses: number;
        in_progress_courses: number;
        failed_courses: number;
        /**
         * Tiến độ theo chương trình, cùng cách tính với trang Môn học (`computeCurriculumBlocks`).
         * null khi chưa chọn chương trình.
         */
        course_plan: {
            required_courses: number;
            elective_courses: number;
            total_courses: number;
            completed_courses: number;
            planned_credits: number;
            completed_credits: number;
        } | null;
    };
    gpa: {
        gpa_10: number | null;
        gpa_4: number | null;
        graded_credits: number;
        ungraded_courses: number;
        official: { gpa_10: number | null; gpa_4: number | null; updated_at: string | null } | null;
    };
    grades: { letter: string; courses: number; credits: number }[];
    /** Tín chỉ theo kiểu môn so với yêu cầu (suy ra từ chương trình); rỗng khi chưa chọn chương trình. */
    by_type: { code: string; name: string; required: number; completed: number; in_progress: number; remaining: number }[];
    graduation_thresholds: {
        kind: 'internship' | 'specialized_project' | 'thesis';
        label: string;
        ratio: number;
        needed_credits: number;
        met: boolean;
        missing_credits: number;
        course_codes: string[];
    }[];
    workload: {
        courses: (AnalyticsCourseRef & {
            course_type: string | null;
            hours: AnalyticsHours | null;
            weights: Record<string, number> | null;
            final_exam: { format: string | null; minutes: number | null } | null;
        })[];
        hours: AnalyticsHours;
    };
    retakes: { failed: AnalyticsCourseRef[]; improving: AnalyticsCourseRef[] };
    backlog: (AnalyticsCourseRef & { semester: string; status: AnalyticsCourseStatus })[];
    bottlenecks: (AnalyticsCourseRef & {
        status: AnalyticsCourseStatus;
        blocked_courses: number;
        blocked_credits: number;
        direct: string[];
    })[];
}
