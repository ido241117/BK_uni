import { PlanningPolicy } from '../planner/graduation-policy';
import { Injectable } from '@nestjs/common';
import { InjectRepository } from '@nestjs/typeorm';
import { Repository } from 'typeorm';
import { currentSemester } from '../common/semester';
import { CourseCategoryMember } from '../curriculum/entities/course-category-member.entity';
import { CourseCategory } from '../curriculum/entities/course-category.entity';
import { CourseGroupMember } from '../curriculum/entities/course-group-member.entity';
import { CourseGroup } from '../curriculum/entities/course-group.entity';
import { CourseRelation } from '../curriculum/entities/course-relation.entity';
import { CurriculumSpecialization } from '../curriculum/entities/curriculum-specialization.entity';
import { CurriculumCourse } from '../curriculum/entities/curriculum-course.entity';
import { Curriculum } from '../curriculum/entities/curriculum.entity';
import { Course } from '../course/entities/course.entity';
import { CourseOutline } from '../outline/entities/course-outline.entity';
import { CourseResultStatus, StudentCourseResult } from '../student/entities/student-course-result.entity';
import { toStudentStatus } from '../student/student-progress.service';
import { StudentProfile } from '../student/entities/student-profile.entity';
import { AnalyticsInput, AnalyticsResult, computeAnalytics, OutlineFacts, outlineFacts } from './analytics-compute';
import { orderGroupsLikeApi } from './curriculum-blocks';

/** Đọc dữ liệu của tài khoản đang đăng nhập rồi giao cho `computeAnalytics`. Chỉ đọc, không ghi gì. */
@Injectable()
export class AnalyticsService {
  constructor(
    @InjectRepository(StudentProfile) private readonly profiles: Repository<StudentProfile>,
    @InjectRepository(StudentCourseResult) private readonly studentCourses: Repository<StudentCourseResult>,
    @InjectRepository(Curriculum) private readonly curricula: Repository<Curriculum>,
    @InjectRepository(CurriculumCourse) private readonly curriculumCourses: Repository<CurriculumCourse>,
    @InjectRepository(CourseCategory) private readonly categories: Repository<CourseCategory>,
    @InjectRepository(CourseCategoryMember) private readonly categoryMembers: Repository<CourseCategoryMember>,
    @InjectRepository(CourseRelation) private readonly relations: Repository<CourseRelation>,
    @InjectRepository(CourseOutline) private readonly outlines: Repository<CourseOutline>,
    @InjectRepository(CurriculumSpecialization) private readonly specializations: Repository<CurriculumSpecialization>,
    @InjectRepository(CourseGroup) private readonly groups: Repository<CourseGroup>,
    @InjectRepository(CourseGroupMember) private readonly groupMembers: Repository<CourseGroupMember>,
  ) {}

  async forUser(userId: string, today = new Date()): Promise<AnalyticsResult> {
    const profile = await this.profiles.findOne({ where: { user_id: userId } });
    const curriculumId = profile?.curriculum_id ?? null;
    const [curriculum, items, categories, members, relations, studentCourses, specs, groups, groupMembers] =
      await Promise.all([
      curriculumId ? this.curricula.findOne({ where: { id: curriculumId } }) : null,
      curriculumId ? this.curriculumCourses.find({ where: { curriculum_id: curriculumId }, relations: { course: true } }) : [],
      curriculumId ? this.categories.find({ where: { curriculum_id: curriculumId } }) : [],
      curriculumId ? this.categoryMembers.find({ where: { curriculum_id: curriculumId } }) : [],
      curriculumId ? this.relations.find({ where: { curriculum_id: curriculumId } }) : [],
      this.studentCourses.find({ where: { user_id: userId }, relations: { course: true } }),
      curriculumId ? this.specializations.find({ where: { curriculum_id: curriculumId } }) : [],
      // Cùng thứ tự với GET /curricula/:id/groups (ORDER BY name theo collation DB).
      curriculumId ? this.groups.find({ where: { curriculum_id: curriculumId }, order: { name: 'ASC' } }) : [],
      curriculumId ? this.groupMembers.find({ where: { curriculum_id: curriculumId } }) : [],
    ]);
    const groupName = new Map(groups.map((g) => [g.id, g.name]));
    const creditOf = new Map(items.filter((it) => it.course).map((it) => [it.course_id, it.course.credits]));

    const codes = [...new Set(studentCourses.filter((sc) => sc.course).map((sc) => sc.course.code))];
    const input: AnalyticsInput = {
      policy: await PlanningPolicy.load(this.profiles.manager),
      curriculum: curriculum ? { code: curriculum.source_code ?? curriculum.code, name: curriculum.name,
        total_credits: curriculum.total_credits, cohort: curriculum.cohort } : null,
      admission_year: null,
      current_semester: profile?.current_semester ?? currentSemester(today),
      curriculum_courses: items.filter((it) => it.course).map((it) => ({
        course_id: it.course_id, code: it.course.code, name: it.course.name, credits: it.course.credits,
        recommended_year: it.recommended_year, recommended_term: it.recommended_term,
      })),
      categories: categories.map((c) => ({
        name: c.name, kind: c.kind, course_ids: members.filter((m) => m.category_id === c.id).map((m) => m.course_id),
      })),
      relations: relations.map((r) => ({ course_id: r.course_id, related_course_id: r.related_course_id, type: r.type })),
      student_courses: studentCourses.filter((sc) => sc.course).map((sc) => ({
        course_id: sc.course_id, code: sc.course.code, name: sc.course.name, credits: sc.course.credits,
        status: toStudentStatus(sc.status), score: sc.score, letter_grade: sc.letter_grade, passed_before: sc.status === CourseResultStatus.PASSED,
      })),
      outlines: await this.outlineFactsFor(codes),
      course_types: await this.courseTypesFor([...new Set([...codes, ...items.filter((it) => it.course)
        .map((it) => it.course.code)])]),
      official: null,
      specializations: specs.map((s) => ({ id: s.id, code: s.code, name: s.name })),
      specialization_groups: groups.filter((g) => g.specialization_id).map((g) => ({
        specialization_id: g.specialization_id!,
        parent_name: g.parent_group_id ? groupName.get(g.parent_group_id) ?? null : null,
        required_credits: g.required_credits,
        course_ids: groupMembers.filter((m) => m.group_id === g.id).map((m) => m.course_id),
      })),
      target_specialization_id: profile?.specialization_id ?? null,
      specialization_required: curriculum?.specialization_required ?? false,
      block_groups: orderGroupsLikeApi(groups.map((g) => ({
        id: g.id, name: g.name, specialization_id: g.specialization_id, pool_scope: g.pool_scope,
        pool_course_credits: g.pool_course_credits, required_count: g.required_count, required_credits: g.required_credits,
        members: groupMembers.filter((m) => m.group_id === g.id)
          .map((m) => ({ course_id: m.course_id, credits: creditOf.get(m.course_id) ?? 0 })),
      }))),
    };
    return computeAnalytics(input);
  }

  /**
   * Kiểu môn (Đại cương, Cơ sở ngành…) của nhiều mã: chỉ đọc `content->'course_type'` thay vì cả JSON đề cương.
   * Cùng quy tắc chọn phiên bản với `outlineFactsFor`: ưu tiên bậc đại học, rồi bản cập nhật mới nhất.
   */
  private async courseTypesFor(codes: string[]): Promise<Map<string, { code: string; name: string }>> {
    if (!codes.length) return new Map();
    const rows = await this.latestOutlineContent(codes);
    return new Map(rows.flatMap(({ code, content }) => {
      const type = (content as { course_type?: { code?: string; name?: { vi?: string } } }).course_type;
      return type?.code ? [[code, { code: type.code, name: type.name?.vi ?? type.code }]] : [];
    }));
  }

  private async outlineFactsFor(codes: string[]): Promise<Map<string, OutlineFacts>> {
    if (!codes.length) return new Map();
    const rows = await this.latestOutlineContent(codes);
    return new Map(rows.map(row => [row.code, outlineFacts(row.content)]));
  }

  private latestOutlineContent(codes: string[]) {
    return this.outlines.createQueryBuilder('o')
      .innerJoin(Course, 'c', 'c.id = o.course_id')
      .distinctOn(['c.code'])
      .select('c.code', 'code')
      .addSelect('o.content', 'content')
      .where('c.code IN (:...codes)', { codes })
      .orderBy('c.code')
      .addOrderBy('o.applies_from', 'DESC', 'NULLS LAST')
      .addOrderBy('o.version', 'DESC')
      .getRawMany<{ code: string; content: object }>();
  }
}

/** GPA chính thức in trên file myBK (PDF / chữ dán), dùng để đối chiếu với GPA web tự tính. */
export function officialGpa(data: Record<string, unknown> | undefined): AnalyticsInput['official'] {
  const student = (data?.student ?? null) as Record<string, unknown> | null;
  // myBK in dạng "8.12/10" và "3.45/4.0": lấy phần trước dấu "/".
  const num = (v: unknown) => {
    const head = String(v ?? '').split('/')[0].trim().replace(',', '.');
    const n = Number(head);
    return head !== '' && Number.isFinite(n) ? n : null;
  };
  const gpa10 = num(student?.gpa_10);
  const gpa4 = num(student?.gpa_4);
  if (gpa10 == null && gpa4 == null) return null;
  return { gpa_10: gpa10, gpa_4: gpa4, updated_at: typeof data?.updated_at === 'string' ? data.updated_at : null };
}
