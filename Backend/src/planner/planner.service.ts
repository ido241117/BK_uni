import { PlanningPolicy } from '../planner/graduation-policy';
import { readRoadmap, writeRoadmap } from './roadmap.store';
import { BadRequestException, Injectable } from '@nestjs/common';
import { InjectRepository } from '@nestjs/typeorm';
import { In, Repository } from 'typeorm';
import { CourseOpenedSemester } from '../course/entities/course-opened-semester.entity';
import { Course } from '../course/entities/course.entity';
import { CourseCategoryMember } from '../curriculum/entities/course-category-member.entity';
import { CourseCategory } from '../curriculum/entities/course-category.entity';
import { CourseGroupMember } from '../curriculum/entities/course-group-member.entity';
import { CourseGroup } from '../curriculum/entities/course-group.entity';
import { CourseRelation } from '../curriculum/entities/course-relation.entity';
import { CurriculumCourse } from '../curriculum/entities/curriculum-course.entity';
import { CurriculumSpecialization } from '../curriculum/entities/curriculum-specialization.entity';
import { Curriculum } from '../curriculum/entities/curriculum.entity';
import { CourseResultStatus, StudentCourseResult } from '../student/entities/student-course-result.entity';
import { toStudentStatus } from '../student/student-progress.service';
import { StudentPlannerSettings } from '../student/entities/student-planner-settings.entity';
import { StudentProfile } from '../student/entities/student-profile.entity';
import { SolvePlanDto } from './dto/solve-plan.dto';
import { buildPlannerInput, PlannerSource, REQUIRED_BLOCK } from './planner-input';
import { SolverClient } from './solver.client';

@Injectable()
export class PlannerService {
  constructor(
    @InjectRepository(StudentProfile) private readonly profiles: Repository<StudentProfile>,
    @InjectRepository(Curriculum) private readonly curricula: Repository<Curriculum>,
    @InjectRepository(CurriculumCourse) private readonly curriculumCourses: Repository<CurriculumCourse>,
    @InjectRepository(CourseGroup) private readonly groups: Repository<CourseGroup>,
    @InjectRepository(CourseGroupMember) private readonly groupMembers: Repository<CourseGroupMember>,
    @InjectRepository(CourseRelation) private readonly relations: Repository<CourseRelation>,
    @InjectRepository(CourseCategory) private readonly categories: Repository<CourseCategory>,
    @InjectRepository(CourseCategoryMember) private readonly categoryMembers: Repository<CourseCategoryMember>,
    @InjectRepository(CurriculumSpecialization) private readonly specializations: Repository<CurriculumSpecialization>,
    @InjectRepository(CourseOpenedSemester) private readonly opened: Repository<CourseOpenedSemester>,
    @InjectRepository(Course) private readonly courses: Repository<Course>,
    @InjectRepository(StudentPlannerSettings) private readonly plannerSettings: Repository<StudentPlannerSettings>,
    private readonly solverClient: SolverClient,
  ) {}

  async loadSource(userId: string): Promise<PlannerSource> {
    const profile = await this.profiles.findOne({ where: { user_id: userId } });
    if (!profile?.curriculum_id) {
      throw new BadRequestException('Bạn chưa chọn chương trình đào tạo trong hồ sơ, nên chưa gợi ý lộ trình được.');
    }
    const curriculumId = profile.curriculum_id;
    const curriculum = await this.curricula.findOneOrFail({ where: { id: curriculumId } });
    const [items, groups, members, relations, categories, categoryMembers, specializations, studentCourses] =
      await Promise.all([
        this.curriculumCourses.find({ where: { curriculum_id: curriculumId }, relations: { course: true } }),
        this.groups.find({ where: { curriculum_id: curriculumId } }),
        this.groupMembers.find({ where: { curriculum_id: curriculumId } }),
        this.relations.find({ where: { curriculum_id: curriculumId } }),
        this.categories.find({ where: { curriculum_id: curriculumId } }),
        this.categoryMembers.find({ where: { curriculum_id: curriculumId } }),
        this.specializations.find({ where: { curriculum_id: curriculumId } }),
        this.profiles.manager.find(StudentCourseResult, { where: { user_id: userId }, relations: { course: true } }),
      ]);
    const courseIds = items.map((it) => it.course_id);
    const openedSemesters = courseIds.length ? await this.opened.find({ where: { course_id: In(courseIds) } }) : [];
    const course = (c: { id: string; code: string; name: string; credits: number }) =>
      ({ id: c.id, code: c.code, name: c.name, credits: c.credits });
    return {
      curriculum: {
        code: curriculum.code, name: curriculum.name, cohort: curriculum.cohort,
        duration_years: curriculum.duration_years, min_semester_credits: curriculum.min_semester_credits,
        max_semester_credits: curriculum.max_semester_credits,
      },
      items: items.map((it) => ({ course: course(it.course), recommended_year: it.recommended_year,
        recommended_term: it.recommended_term })),
      groups: groups.map((g) => ({
        id: g.id, name: g.name, kind: g.kind, required_count: g.required_count, required_credits: g.required_credits,
        pool_scope: g.pool_scope, pool_course_credits: g.pool_course_credits, specialization_id: g.specialization_id,
        parent_group_id: g.parent_group_id,
        member_course_ids: members.filter((m) => m.group_id === g.id).map((m) => m.course_id),
      })),
      relations: relations.map((r) => ({ course_id: r.course_id, related_course_id: r.related_course_id, type: r.type })),
      categories: categories.map((c) => ({
        name: c.name, kind: c.kind, member_course_ids: categoryMembers.filter((m) => m.category_id === c.id).map((m) => m.course_id),
      })),
      specializations: specializations.map((s) => ({ id: s.id, code: s.code })),
      policy: await PlanningPolicy.load(this.profiles.manager),
      openedSemesters: openedSemesters.map((o) => ({ course_id: o.course_id, semester_code: o.semester_code })),
      profile: { admission_year: null, target_specialization_id: profile.specialization_id,
        current_semester: profile.current_semester },
      studentCourses: studentCourses.filter((sc) => sc.course).map((sc) => ({
        course: course(sc.course), status: toStudentStatus(sc.status), score: sc.score, letter_grade: sc.letter_grade,
        passed_before: sc.status === CourseResultStatus.PASSED,
        counted_block: deriveCountedBlock(sc.course_id, profile.specialization_id, items, groups, members),
      })),
    };
  }

  async getSettings(userId: string) {
    return this.plannerSettings.manager.transaction(async m => {
      // Serialize reads with writes so plan headers and child rows share a snapshot.
      await m.findOne(StudentProfile, {where:{user_id:userId},lock:{mode:'pessimistic_read'}});
      return readRoadmap(m,userId);
    });
  }

  async saveSettings(userId: string, settings: Record<string, unknown>, revision?:string) {
    return this.plannerSettings.manager.transaction(async m => {
      if ('scenario' in settings || 'plans' in settings)
        return writeRoadmap(m,userId,settings,revision);
      // Old clients may still submit flat preferences. Never overwrite a migrated record.
      if ('format' in settings || Buffer.byteLength(JSON.stringify(settings)) > 200_000)
        throw new BadRequestException('Cài đặt không hợp lệ.');
      await m.findOne(StudentProfile,{where:{user_id:userId},lock:{mode:'pessimistic_write'}});
      const previous=await m.findOneBy(StudentPlannerSettings,{user_id:userId});
      if(previous?.settings.format || previous?.settings.plans)
        throw new BadRequestException('Hãy cập nhật trang trước khi lưu.');
      await m.upsert(StudentPlannerSettings,{user_id:userId,settings:settings as never},['user_id']);
      return {settings};
    });
  }

  async solve(userId: string, dto: SolvePlanDto): Promise<Record<string, unknown>> {
    const source = await this.loadSource(userId);
    // Tra mã môn sinh viên gõ vào ô tự chọn tự do; mã không có thì báo rõ, không giải.
    const codes = [...new Set((dto.free_choices ?? []).map((f) => String(f?.course_code ?? '').trim().toUpperCase()))]
      .filter(Boolean);
    if (codes.length) {
      const found = await this.courses.find({ where: { code: In(codes) } });
      const missing = codes.filter((c) => !found.some((f) => f.code === c));
      if (missing.length) throw new BadRequestException(`Không tìm thấy môn: ${missing.join(', ')}`);
      source.freeCourses = found.map((c) => ({ id: c.id, code: c.code, name: c.name, credits: c.credits }));
      dto = { ...dto, free_choices: (dto.free_choices ?? []).map((f) => ({ ...f, course_code: f.course_code.trim().toUpperCase() })) };
    }
    const input = buildPlannerInput(source, dto);
    const result = await this.solverClient.run(input, dto.solver ?? 'cpsat');
    return withCourseNames(result, input.courses, source.curriculum.code);
  }
}

/**
 * Gắn tên môn vào từng môn của lộ trình và mã chương trình đã dùng để giải.
 * Trang Gợi ý hiện tên kể cả khi bản lưu thuộc chương trình khác, và biết để cảnh báo khi lệch chương trình trong Hồ sơ.
 */
export function withCourseNames(
  result: Record<string, unknown>, courses: { code: string; name: string }[], curriculumCode: string,
): Record<string, unknown> {
  const nameOf = new Map(courses.map((c) => [c.code, c.name]));
  const semesters = Array.isArray(result.semesters)
    ? (result.semesters as { courses?: { code: string }[] }[]).map((s) => ({
      ...s,
      courses: (s.courses ?? []).map((c) => (nameOf.has(c.code) ? { ...c, name: nameOf.get(c.code) } : c)),
    }))
    : result.semesters;
  return { ...result, ...(semesters !== undefined ? { semesters } : {}), curriculum_code: curriculumCode };
}

function deriveCountedBlock(
  courseId: string, specializationId: string | null, items: CurriculumCourse[],
  groups: CourseGroup[], members: CourseGroupMember[],
): string | null {
  const groupIds = new Set(members.filter(member => member.course_id === courseId).map(member => member.group_id));
  const specialization = specializationId && groups.find(group =>
    group.specialization_id === specializationId && groupIds.has(group.id));
  if (specialization) return specialization.id;
  const root = groups.find(group => !group.parent_group_id && groupIds.has(group.id));
  if (root) return root.id;
  return items.some(item => item.course_id === courseId) ? REQUIRED_BLOCK : null;
}
