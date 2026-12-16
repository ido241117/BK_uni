import type { PageParams } from './common';

/** Thông tin môn tối thiểu mà các endpoint khác nhúng kèm. */
export interface CourseSummary {
    id: string;
    code: string;
    name: string;
    credits: number;
}

export type Course = CourseSummary;

export interface CourseOpenedSemester {
    course_id: string;
    semester_code: string;
}

export interface CourseQueryParams extends PageParams {
    search?: string;
}

export interface CoursePayload {
    code: string;
    name: string;
    credits: number;
}
