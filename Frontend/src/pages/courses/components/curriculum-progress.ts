import {
    COURSE_GROUP_KIND,
    COURSE_GROUP_SCOPE,
    STUDENT_COURSE_STATUS,
    type CourseGroup,
    type CurriculumCourse,
    type MybkProgressBlock,
    type MybkProgressCourse,
    type MybkProgressData,
    type StudentCourse,
} from '@/types';
import { computeCurriculumBlocks } from '@/utils/curriculum-credits';

/** Tên khối các môn không thuộc khối tự chọn nào, trùng `REQUIRED_BLOCK` (backend suy ra, id "required"). */
export const REQUIRED_BLOCK_NAME = 'Bắt buộc';

/** Kỳ khuyến nghị kiểu myBK (vd "241") từ khóa và năm/kỳ trong chương trình. */
export const recommendedSemesterOf = (cohort: number, year: number | null, term: number | null) =>
    (year && term ? `${(cohort % 100) + year - 1}${term}` : null);

const byPlan = (a: CurriculumCourse, b: CurriculumCourse) => (a.recommended_year ?? 99) - (b.recommended_year ?? 99)
    || (a.recommended_term ?? 9) - (b.recommended_term ?? 9) || a.course.code.localeCompare(b.course.code);

/**
 * Sinh viên chưa nhập file myBK (30/11): dựng dữ liệu cùng dạng file tiến độ từ chương trình đã chọn ở Hồ sơ, để
 * trang Môn học hiện cùng một bảng và dùng chung Hiệu chỉnh. Khối = môn bắt buộc (không thuộc khối tự chọn nào) +
 * từng khối gốc của chương trình; "đạt" = trạng thái Đã hoàn thành trên web; tín chỉ khối tính như trang Hồ sơ.
 */
export const curriculumProgressData = (
    curriculum: { code: string; source_code?: string | null },
    items: CurriculumCourse[],
    allGroups: CourseGroup[],
    statuses: StudentCourse[],
): MybkProgressData => {
    const completed = statuses.filter(s => s.status === STUDENT_COURSE_STATUS.COMPLETED);
    const doneIds = new Set(completed.map(s => s.course_id));
    const progress = computeCurriculumBlocks(items, allGroups, completed.map(s => ({ course_id: s.course_id, credits: s.course.credits })));
    const row = (c: { id: string; code: string; name: string; credits: number }): MybkProgressCourse => ({
        code: c.code, name: c.name, credits: c.credits, passed: doneIds.has(c.id),
    });

    const listed = new Set(allGroups
        .filter(g => g.specialization_id === null && g.pool_scope === COURSE_GROUP_SCOPE.LISTED)
        .flatMap(g => g.members.map(m => m.course_id)));
    const blocks: MybkProgressBlock[] = progress.map(block => {
        const group = block.group;
        const courses = group
            ? [...group.members].sort((a, b) => a.course.code.localeCompare(b.course.code)).map(m => row(m.course))
            : items.filter(it => !listed.has(it.course_id)).sort(byPlan).map(it => row(it.course));
        return {
            name: group?.name ?? REQUIRED_BLOCK_NAME,
            kind: !group || group.kind === COURSE_GROUP_KIND.REQUIRED ? 'BB' : 'TC',
            required_credits: block.needCredits,
            earned_credits: block.doneCredits,
            courses,
        };
    });
    return {
        format: 'curriculum',
        official_program_code: curriculum.source_code ?? curriculum.code,
        specialization: null,
        total_required: blocks.reduce((sum, b) => sum + b.required_credits, 0),
        total_earned: blocks.reduce((sum, b) => sum + b.earned_credits, 0),
        updated_at: null,
        blocks,
        graduation_conditions: [],
    };
};
