import type {
    AnalyticsResult, CourseGroup, CourseRelation, CourseSummary, Curriculum, CurriculumCourse, PlanResult, StudentCourse,
    StudentProfile,
} from '@/types';

/** Synthetic curriculum and student used by the Frontend tests (no real student data). */
const stamp = { created_at: '2026-01-01T00:00:00Z', updated_at: '2026-01-01T00:00:00Z', updated_by: null };

export const CURRICULUM_ID = 'cur-syn';
export const course = (code: string, credits = 3): CourseSummary => ({ id: `c-${code}`, code, name: `Synthetic ${code}`, credits });

export const curriculum: Curriculum = {
    id: CURRICULUM_ID, ...stamp, code: 'SYN-2025', name: 'Synthetic programme', major: 'X', faculty: 'X', cohort: 2025,
    duration_years: 4, min_semester_credits: 11, max_semester_credits: 21, description: null, total_credits: 128,
    specialization_required: false, source_system: null, source_code: null, source_id: null, source_version: null,
    name_en: null, profile_source_code: null, source_synced_at: null,
};

export const profile: StudentProfile = {
    user_id: 'student-1', curriculum_id: CURRICULUM_ID, specialization_id: null, current_semester: '261',
};

const assignment = (code: string, year: number | null, term: number | null, credits = 3): CurriculumCourse => ({
    curriculum_id: CURRICULUM_ID, course_id: `c-${code}`, recommended_year: year, recommended_term: term, course: course(code, credits),
});
export const curriculumCourses: CurriculumCourse[] = [
    assignment('SY1001', 1, 1), assignment('SY1002', 1, 2), assignment('SY2001', 2, 1, 4),
    assignment('SY2002', 2, 2), assignment('SY3001', 3, 1),
];

export const groups: CourseGroup[] = [];

const relation = (courseCode: string, relatedCode: string, type: CourseRelation['type'] = 'prerequisite'): CourseRelation => ({
    id: `r-${courseCode}-${relatedCode}`, curriculum_id: CURRICULUM_ID, course_id: `c-${courseCode}`, course_code: courseCode,
    related_course_id: `c-${relatedCode}`, related_course_code: relatedCode, type,
});
/** SY2001 needs SY1002 (not yet passed); SY3001 needs SY2001. */
export const relations: CourseRelation[] = [relation('SY2001', 'SY1002'), relation('SY3001', 'SY2001')];

export const studentCourse = (code: string, status: StudentCourse['status'], extra: Partial<StudentCourse> = {}): StudentCourse => ({
    id: `sc-${code}`, ...stamp, user_id: profile.user_id, course_id: `c-${code}`, status, course: course(code), ...extra,
});
export const myCourses: StudentCourse[] = [studentCourse('SY1001', 'completed', { score: '8.0' }), studentCourse('SY1002', 'in-progress')];

export const analytics = (overrides: Partial<AnalyticsResult> = {}): AnalyticsResult => ({
    curriculum: { code: curriculum.code, name: curriculum.name },
    specialization: { required: false, items: [] },
    current_semester: '261',
    has_courses: true,
    credits: {
        required: 128, completed: 45, in_progress: 6, failed: 0, completed_courses: 15, in_progress_courses: 2, failed_courses: 0,
        course_plan: null,
    },
    gpa: { gpa_10: null, gpa_4: null, graded_credits: 0, ungraded_courses: 15, official: null },
    grades: [],
    by_type: [],
    graduation_thresholds: [],
    workload: { courses: [], hours: { theory: 0, lab: 0, self_study: 0, other: 0 } },
    retakes: { failed: [], improving: [] },
    backlog: [],
    bottlenecks: [],
    ...overrides,
});

/** Solver results as the Backend forwards them. */
export const planResult = (overrides: Partial<PlanResult> = {}): PlanResult => ({
    status: 'OPTIMAL',
    solver: 'cpsat',
    graduation_semester: '272',
    violations: [],
    curriculum_code: curriculum.code,
    semesters: [
        { semester_code: '262', credits: 3, courses: [{ code: 'SY2002', credits: 3, reason: 'required', locked: false }] },
        { semester_code: '271', credits: 4, courses: [{ code: 'SY2001', credits: 4, reason: 'required', locked: false }] },
        { semester_code: '272', credits: 3, courses: [{ code: 'SY3001', credits: 3, reason: 'required', locked: false }] },
    ],
    course_facts: {
        SY2002: { prerequisites: [], corequisites: [], summer: 'history', terms: ['1', '2'] },
        // SY1002 is in progress and assumed passed, so the solver no longer lists it.
        SY2001: { prerequisites: [], corequisites: [], summer: 'no_history', terms: ['1'] },
        SY3001: { prerequisites: ['SY2001'], corequisites: [], summer: 'excluded', terms: ['1', '2'] },
    },
    credit_rules: { main_max: 21, summer_max: 9 },
    ...overrides,
});
