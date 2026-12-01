import { BadGatewayException, BadRequestException, Injectable } from '@nestjs/common';
import { InjectRepository } from '@nestjs/typeorm';
import { readFileSync } from 'fs';
import { join } from 'path';
import { EntityManager, In, Not, Repository } from 'typeorm';
import { CourseOpenedSemester } from '../course/entities/course-opened-semester.entity';
import { Course } from '../course/entities/course.entity';
import { CourseCategoryMember } from '../curriculum/entities/course-category-member.entity';
import { CourseCategory } from '../curriculum/entities/course-category.entity';
import { CourseGroupMember } from '../curriculum/entities/course-group-member.entity';
import { CourseGroup } from '../curriculum/entities/course-group.entity';
import { CourseRelation } from '../curriculum/entities/course-relation.entity';
import { CurriculumCourse } from '../curriculum/entities/curriculum-course.entity';
import { CurriculumRegulation } from '../curriculum/entities/curriculum-regulation.entity';
import { CurriculumSpecialization } from '../curriculum/entities/curriculum-specialization.entity';
import { Curriculum } from '../curriculum/entities/curriculum.entity';
import { StudentCourseStatus } from '../student/enum/student-course-status';
import { StudentCourse } from '../student/entities/student-course.entity';
import { StudentPlannerSettings } from '../student/entities/student-planner-settings.entity';
import { StudentProfile } from '../student/entities/student-profile.entity';
import { StudentProgressImport } from '../student/entities/student-progress-import.entity';
import { SolvePlanDto } from './dto/solve-plan.dto';
import { analyzeMybk, CatalogCourse, MybkParsed } from './mybk-check';
import { importedCodes, ImportedFile, planImportStatuses } from './mybk-import';
import { certificateCourses, reviewMybk, ReviewCurriculum, ReviewFile } from './mybk-review';
import { currentSemester } from '../common/semester';
import { AdjustMybkDto } from './dto/adjust-mybk.dto';
import { InterestTag, interestTagsFor } from './interest-tags';
import { buildPlannerInput, PlannerSource, REQUIRED_BLOCK } from './planner-input';
import { PlannerRunner } from './planner.runner';

/**
 * Đọc dữ liệu, ghép đầu vào, gọi bộ giải; nhập file myBK; nút Hiệu chỉnh; trạng thái trang Gợi ý.
 *
 * Database là nguồn duy nhất về tiến độ (30/11): `student_courses` (trạng thái, điểm, ghi chú, khối chọn),
 * `student_profiles` (chương trình, học kỳ hiện tại), `student_planner_settings` (trang Gợi ý).
 * `student_progress_imports` chỉ là bản chụp file của lần nhập gần nhất để trang Môn học hiện lại giống myBK;
 * không phần nào khác đọc nó để tính toán.
 */

@Injectable()
export class PlannerService {
  constructor(
    @InjectRepository(StudentProfile) private readonly profiles: Repository<StudentProfile>,
    @InjectRepository(StudentCourse) private readonly studentCourses: Repository<StudentCourse>,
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
    @InjectRepository(StudentProgressImport) private readonly progress: Repository<StudentProgressImport>,
    @InjectRepository(StudentPlannerSettings) private readonly plannerSettings: Repository<StudentPlannerSettings>,
    @InjectRepository(CurriculumRegulation) private readonly regulations: Repository<CurriculumRegulation>,
    private readonly runner: PlannerRunner,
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
        this.studentCourses.find({ where: { user_id: userId }, relations: { course: true } }),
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
        name: c.name, member_course_ids: categoryMembers.filter((m) => m.category_id === c.id).map((m) => m.course_id),
      })),
      specializations: specializations.map((s) => ({ id: s.id, code: s.code })),
      openedSemesters: openedSemesters.map((o) => ({ course_id: o.course_id, semester_code: o.semester_code })),
      profile: { admission_year: profile.admission_year, target_specialization_id: profile.target_specialization_id,
        current_semester: profile.current_semester },
      studentCourses: studentCourses.filter((sc) => sc.course).map((sc) => ({
        course: course(sc.course), status: sc.status, score: sc.score, letter_grade: sc.letter_grade,
        passed_before: sc.passed_before, counted_block: countedBlock(sc),
      })),
    };
  }

  /** Gọi `python -m instances.importers.hcmut.mybk`; lỗi đọc file thành HTTP 400 kèm câu tiếng Việt. */
  private async readMybkFile(file: Buffer): Promise<Record<string, unknown>> {
    let parsed: Record<string, unknown>;
    try {
      parsed = await this.runner.readMybk(file);
    } catch (error) {
      throw new BadGatewayException((error as Error).message);
    }
    if (parsed.status !== 'OK') {
      throw new BadRequestException((parsed.error as string) ?? 'Không đọc được file tiến độ.');
    }
    return parsed;
  }

  /**
   * T28: đọc PDF tiến độ myBK rồi, trong một transaction, ghi đè dòng tiến độ của tài khoản và ghi trạng thái
   * môn đúng như file (✓ -> Đã hoàn thành, "--" -> Chưa học). Môn không có trong file không bị đụng tới.
   * File gốc không được lưu.
   */
  /** PDF "Tiến độ hoàn thành CTĐT", hoặc chữ dán từ trang đó (frontend gửi thành file .txt; `format: 'text'`, 21/11). */
  private async readMybkPdf(file: Buffer) {
    const parsed = await this.readMybkFile(file);
    if (parsed.format !== 'pdf' && parsed.format !== 'text') {
      throw new BadRequestException('Chỉ nhận file PDF "Tiến độ hoàn thành CTĐT" của myBK, hoặc nội dung trang đó dán vào.');
    }
    return parsed;
  }

  /** Chương trình có `source_code` = mã CTĐT myBK của file (132 chương trình, không trùng mã, kiểm 21/11). */
  private findBySourceCode(code: unknown) {
    return typeof code === 'string' && code ? this.curricula.findOne({ where: { source_code: code } }) : Promise.resolve(null);
  }

  /**
   * T32: đọc PDF, tìm chương trình theo mã myBK, liệt kê mâu thuẫn và trạng thái môn sẽ đổi. Không ghi gì.
   * Trả cả nội dung file (`file`, gồm thông tin sinh viên) để sinh viên xem trước khi xác nhận.
   */
  async reviewMybk(userId: string, file: Buffer) {
    const parsed = await this.readMybkPdf(file);
    const reviewFile = parsed as unknown as ReviewFile;
    const codes = importedCodes(parsed as unknown as ImportedFile);
    const [matched, profile, previous, studentCourses, catalog] = await Promise.all([
      this.findBySourceCode(parsed.official_program_code),
      this.profiles.findOne({ where: { user_id: userId } }),
      this.progress.findOne({ where: { user_id: userId }, select: { id: true } }),
      this.studentCourses.find({ where: { user_id: userId }, relations: { course: true } }),
      codes.length ? this.courses.find({ where: { code: In(codes) } }) : Promise.resolve([]),
    ]);
    let curriculum: ReviewCurriculum | null = null;
    if (matched) {
      const [items, regulations] = await Promise.all([
        this.curriculumCourses.find({ where: { curriculum_id: matched.id }, relations: { course: true } }),
        this.regulations.find({ where: { curriculum_id: matched.id } }),
      ]);
      curriculum = {
        id: matched.id, code: matched.code, name: matched.name, cohort: matched.cohort,
        source_code: matched.source_code, source_version: matched.source_version,
        total_credits: matched.total_credits,
        courses: items.filter((it) => it.course)
          .map((it) => ({ code: it.course.code, name: it.course.name, credits: it.course.credits })),
        regulations: regulations.map((r) => ({ name: r.name, detail: r.detail })),
      };
    }
    const chosen = profile?.curriculum_id
      ? await this.curricula.findOne({ where: { id: profile.curriculum_id } }) : null;
    const catalogMap = new Map(catalog.map((c) => [c.code, { name: c.name, credits: c.credits }]));
    const review = reviewMybk({
      file: reviewFile,
      matched: curriculum,
      profileCurriculum: chosen
        ? { id: chosen.id, code: chosen.code, name: chosen.name, source_code: chosen.source_code } : null,
      catalog: catalogMap,
      webStatus: new Map(studentCourses.filter((sc) => sc.course).map((sc) => [sc.course.code, sc.status])),
      webNames: new Map(studentCourses.filter((sc) => sc.course).map((sc) => [sc.course.code, sc.course.name])),
      hasPreviousImport: !!previous,
    });
    return { ...review, file: parsed };
  }

  async importMybk(userId: string, file: Buffer, applyCurriculum = false) {
    const parsed = await this.readMybkPdf(file);
    const imported = parsed as unknown as ImportedFile;
    // Chương trình của file (theo mã myBK): để đặt vào hồ sơ khi được yêu cầu, và để nối mã chứng chỉ (CCGDTC).
    const found = await this.findBySourceCode(imported.official_program_code);
    if (applyCurriculum && !found) {
      throw new BadRequestException(`Không có chương trình nào trên web mang mã myBK ${imported.official_program_code ?? '(trống)'}.`);
    }
    const matched = applyCurriculum ? found : null;
    let certs: ReturnType<typeof certificateCourses> = [];
    if (found) {
      const [items, regulations] = await Promise.all([
        this.curriculumCourses.find({ where: { curriculum_id: found.id }, relations: { course: true } }),
        this.regulations.find({ where: { curriculum_id: found.id } }),
      ]);
      certs = certificateCourses(
        [...imported.blocks.flatMap((b) => b.courses), ...(imported.graduation_conditions ?? [])],
        { courses: items.filter((it) => it.course).map((it) => ({ code: it.course.code })), regulations },
      );
    }
    // CCGDTC đạt → PE1003, PE1005 "Đã hoàn thành" (người duyệt 21/11).
    const extra = certs.flatMap((e) => e.codes.map((code) => ({ code, passed: e.passed })));
    const codes = [...new Set([...importedCodes(imported), ...extra.map((e) => e.code)])];
    const catalog = codes.length ? await this.courses.find({ where: { code: In(codes) } }) : [];
    const planned = planImportStatuses(imported, new Map(catalog.map((c) => [c.code, c.id])), extra);
    const certCodes = new Set(certs.map((e) => e.file_code));
    const plan = { ...planned, unknown_codes: planned.unknown_codes.filter((c) => !certCodes.has(c)) };
    const info = (parsed as { student?: { full_name?: unknown; student_number?: unknown } }).student;
    const text = (v: unknown, max: number) => (typeof v === 'string' && v.trim() ? v.trim().slice(0, max) : null);
    await this.progress.manager.transaction(async (manager) => {
      // Bản chụp file (chỉ để hiện lại trang tiến độ giống myBK); nhập lại thì ghi đè.
      await manager.upsert(StudentProgressImport, {
        user_id: userId,
        format: String(parsed.format), // 'pdf' | 'text' (cột varchar(10))
        official_program_code: imported.official_program_code ?? null,
        source_updated_at: imported.updated_at ?? null,
        // jsonb: TypeORM không suy được kiểu sâu của Record, ép kiểu ở đúng một chỗ này.
        data: parsed as never,
      }, { conflictPaths: ['user_id'] });
      if (plan.items.length) {
        // Chỉ ghi các cột lấy từ file; ghi chú và khối sinh viên chọn giữ nguyên.
        await manager.upsert(
          StudentCourse,
          plan.items.map((it) => ({ user_id: userId, course_id: it.course_id, status: it.status, score: it.score,
            letter_grade: it.letter_grade, passed_before: it.passed_before })),
          { conflictPaths: ['user_id', 'course_id'] },
        );
      }
      // Người duyệt 21/11: sau mỗi lần nhập, trạng thái môn trên web theo đúng file mới. Môn file không nhắc tới
      // (sót từ lần nhập trước, hoặc hiệu chỉnh tay) về mặc định Chưa học; ghi chú, khối chọn của môn đó vẫn giữ.
      const keep = plan.items.map((it) => it.course_id);
      await manager.update(StudentCourse, keep.length ? { user_id: userId, course_id: Not(In(keep)) } : { user_id: userId },
        { status: StudentCourseStatus.NOT_STARTED, score: null, letter_grade: null, passed_before: false });
      await this.applyImportToProfile(manager, userId, matched?.id ?? null, text(info?.full_name, 255), text(info?.student_number, 50));
    });
    return { ...(await this.getProgress(userId)), written_courses: plan.items.length, unknown_codes: plan.unknown_codes,
      curriculum: matched ? { id: matched.id, code: matched.code, name: matched.name, source_code: matched.source_code } : null };
  }

  /**
   * Hồ sơ sau khi nhập file: đặt chương trình theo file (khi được yêu cầu); họ tên, MSSV lấy từ file nếu hồ sơ còn
   * trống (không ghi đè thông tin sinh viên tự nhập; MSSV đã thuộc tài khoản khác thì bỏ qua).
   */
  private async applyImportToProfile(
    manager: EntityManager, userId: string, curriculumId: string | null, fullName: string | null, studentNumber: string | null,
  ) {
    const profile = await manager.findOne(StudentProfile, { where: { user_id: userId } });
    const numberOwner = studentNumber ? await manager.findOne(StudentProfile, { where: { student_number: studentNumber } }) : null;
    const number = numberOwner && numberOwner.user_id !== userId ? null : studentNumber;
    if (!profile) {
      if (curriculumId || fullName || number) {
        await manager.insert(StudentProfile, { user_id: userId, curriculum_id: curriculumId, full_name: fullName, student_number: number });
      }
      return;
    }
    const patch: Partial<StudentProfile> = {};
    if (curriculumId && profile.curriculum_id !== curriculumId) {
      // Chuyên ngành mục tiêu thuộc chương trình cũ: bỏ khi đổi chương trình.
      Object.assign(patch, { curriculum_id: curriculumId, target_specialization_id: null });
    }
    if (!profile.full_name && fullName) patch.full_name = fullName;
    if (!profile.student_number && number) patch.student_number = number;
    if (Object.keys(patch).length) await manager.update(StudentProfile, { user_id: userId }, patch);
  }

  /**
   * T28: bản chụp file tiến độ của lần nhập gần nhất (`data: null` nếu chưa nhập) và học kỳ hiện tại
   * (sinh viên khai ở hồ sơ, hoặc tính theo ngày). Trạng thái, ghi chú, khối chọn từng môn đọc ở `/student-courses/me`.
   */
  async getProgress(userId: string) {
    const [row, profile] = await Promise.all([
      this.progress.findOne({ where: { user_id: userId } }),
      this.profiles.findOne({ where: { user_id: userId }, select: { id: true, current_semester: true } }),
    ]);
    const saved = profile?.current_semester ?? null;
    return {
      imported_at: row?.updated_at ?? null,
      data: row?.data ?? null,
      current_semester: saved ?? currentSemester(),
      current_semester_source: saved ? 'student' : 'auto',
    };
  }

  /**
   * Nút "Hiệu chỉnh" (21/11), trong một transaction, chỉ đụng dữ liệu của chính tài khoản:
   * trạng thái môn (thêm, sửa, xóa môn thêm nhầm), ghi chú và khối chọn từng môn vào `student_courses`;
   * học kỳ hiện tại vào hồ sơ. Không cần đã nhập file myBK.
   */
  async adjustMybk(userId: string, dto: AdjustMybkDto) {
    const latest = new Map(dto.items.map((it) => [it.course_id, it.status])); // trùng môn: lấy lần cuối
    const notes = new Map((dto.notes ?? []).map((n) => [n.course_id, n.note.trim() || null]));
    const blocks = new Map((dto.block_choices ?? []).map((b) => [b.course_id, b.group_id]));
    const ids = [...new Set([...latest.keys(), ...notes.keys(), ...blocks.keys()])];
    const found = ids.length ? await this.courses.find({ where: { id: In(ids) }, select: { id: true } }) : [];
    if (found.length !== ids.length) throw new BadRequestException('Có môn không tồn tại trong danh mục môn học.');
    const groupIds = [...new Set([...blocks.values()].filter((g): g is string => !!g && g !== REQUIRED_BLOCK))];
    const groups = groupIds.length ? await this.groups.find({ where: { id: In(groupIds) }, select: { id: true } }) : [];
    if (groups.length !== groupIds.length) throw new BadRequestException('Có khối không tồn tại.');
    const remove = [...new Set(dto.remove_course_ids ?? [])].filter((id) => !ids.includes(id));

    await this.progress.manager.transaction(async (manager) => {
      if (remove.length) await manager.delete(StudentCourse, { user_id: userId, course_id: In(remove) });
      // Mỗi nhóm cùng một tập cột để `upsert` chỉ ghi đè đúng các cột đó (cột khác giữ nguyên hoặc lấy mặc định).
      const byStatus = (status: StudentCourseStatus) => [...latest].filter(([, s]) => s === status).map(([id]) => id);
      const upsert = async (rows: Partial<StudentCourse>[]) => {
        if (rows.length) await manager.upsert(StudentCourse, rows, { conflictPaths: ['user_id', 'course_id'] });
      };
      // Khai Đã hoàn thành = đã từng đạt (để sau này chuyển sang Đang học là học cải thiện); Chưa học thì bỏ cờ.
      await upsert(byStatus(StudentCourseStatus.COMPLETED)
        .map((course_id) => ({ user_id: userId, course_id, status: StudentCourseStatus.COMPLETED, passed_before: true })));
      await upsert(byStatus(StudentCourseStatus.NOT_STARTED)
        .map((course_id) => ({ user_id: userId, course_id, status: StudentCourseStatus.NOT_STARTED, passed_before: false })));
      await upsert([StudentCourseStatus.IN_PROGRESS, StudentCourseStatus.FAILED]
        .flatMap((status) => byStatus(status).map((course_id) => ({ user_id: userId, course_id, status }))));
      await upsert([...notes].map(([course_id, note]) => ({ user_id: userId, course_id, note })));
      await upsert([...blocks].map(([course_id, group]) => ({
        user_id: userId, course_id, counted_as_required: group === REQUIRED_BLOCK,
        counted_group_id: group && group !== REQUIRED_BLOCK ? group : null,
      })));
      if (dto.current_semester) {
        const profile = await manager.findOne(StudentProfile, { where: { user_id: userId }, select: { id: true } });
        if (profile) await manager.update(StudentProfile, { user_id: userId }, { current_semester: dto.current_semester });
        else await manager.insert(StudentProfile, { user_id: userId, current_semester: dto.current_semester });
      }
    });
    return { ...(await this.getProgress(userId)), written_courses: ids.length, removed_courses: remove.length };
  }

  /** T43 (22/11): trạng thái trang Gợi ý đã lưu (`student_planner_settings`); chưa lưu lần nào thì `null`. */
  async getSettings(userId: string) {
    const row = await this.plannerSettings.findOne({ where: { user_id: userId } });
    return { settings: row?.settings ?? null };
  }

  /** Ghi đè trạng thái trang Gợi ý của chính tài khoản. */
  async saveSettings(userId: string, settings: Record<string, unknown>) {
    if (JSON.stringify(settings).length > 200_000) throw new BadRequestException('Cài đặt quá lớn (tối đa 200 KB).');
    await this.plannerSettings.upsert({ user_id: userId, settings: settings as never }, { conflictPaths: ['user_id'] });
    return { settings };
  }

  /** Đọc file tiến độ myBK và đối chiếu với database (chỉ đọc). File không được lưu. */
  async previewMybk(userId: string, file: Buffer) {
    const parsed = await this.readMybkFile(file);
    const result = parsed as unknown as MybkParsed;
    const codes = [...new Set(result.blocks.flatMap((b) => b.courses.map((c) => c.code)))];
    const profile = await this.profiles.findOne({ where: { user_id: userId } });
    const chosenId = profile?.curriculum_id ?? null;
    const [curricula, links, catalog, studentCourses] = await Promise.all([
      this.curricula.find(),
      this.curriculumCourses.find({ relations: { course: true } }),
      codes.length ? this.courses.find({ where: { code: In(codes) } }) : Promise.resolve([]),
      this.studentCourses.find({ where: { user_id: userId }, relations: { course: true } }),
    ]);
    const byCurriculum = new Map<string, CatalogCourse[]>();
    for (const link of links) {
      if (!link.course) continue;
      const list = byCurriculum.get(link.curriculum_id) ?? [];
      list.push({ id: link.course.id, code: link.course.code, name: link.course.name, credits: link.course.credits });
      byCurriculum.set(link.curriculum_id, list);
    }
    return analyzeMybk({
      parsed: result,
      curricula: curricula.map((c) => ({ id: c.id, code: c.code, name: c.name, cohort: c.cohort,
        courseCodes: (byCurriculum.get(c.id) ?? []).map((x) => x.code) })),
      chosenCurriculumId: chosenId,
      chosenCourses: chosenId ? byCurriculum.get(chosenId) ?? [] : [],
      catalog: catalog.map((c) => ({ id: c.id, code: c.code, name: c.name, credits: c.credits })),
      statusByCode: new Map(studentCourses.filter((s) => s.course).map((s) => [s.course.code, s.status])),
      // Ưu tiên cột myBK trên database (`curricula.source_code`, 132/132 chương trình, 22/11); bảng nối cũ chỉ dự phòng.
      programMap: { ...this.programMap(), ...Object.fromEntries(curricula
        .filter((c) => c.source_code).map((c) => [c.source_code as string, c.code])) },
    });
  }

  /** Bảng nối cũ (T20) mã myBK -> mã chương trình, file trong repo. Chỉ dự phòng khi database không có `source_code`. */
  private programMap(): Record<string, string> {
    try {
      const raw = JSON.parse(readFileSync(join(this.runner.dir, 'instances', 'importers', 'hcmut', 'mybk-program-map.json'), 'utf8'));
      return (raw.programs ?? {}) as Record<string, string>;
    } catch {
      return {};
    }
  }

  /** Interest tags (Clingo tab) that have courses in the student's program; none without a program or tag file. */
  async interestTags(userId: string): Promise<{ tags: InterestTag[] }> {
    const profile = await this.profiles.findOne({ where: { user_id: userId } });
    if (!profile?.curriculum_id) return { tags: [] };
    const [curriculum, items] = await Promise.all([
      this.curricula.findOne({ where: { id: profile.curriculum_id } }),
      this.curriculumCourses.find({ where: { curriculum_id: profile.curriculum_id }, relations: { course: true } }),
    ]);
    let file: unknown = null;
    try {
      file = JSON.parse(readFileSync(join(this.runner.dir, 'instances', 'hcmut', 'course-tags.json'), 'utf8'));
    } catch {
      file = null; // no tag file exported yet
    }
    return { tags: interestTagsFor(file, new Set(items.map((it) => it.course.code)), curriculum?.code) };
  }

  async solve(userId: string, dto: SolvePlanDto): Promise<Record<string, unknown>> {
    const source = await this.loadSource(userId);
    // T62 (giai đoạn 12): tra mã môn sinh viên gõ vào ô tự chọn tự do; mã không có thì báo rõ, không giải.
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
    let result: Record<string, unknown>;
    try {
      result = await this.runner.run(input, dto.solver ?? 'cpsat');
    } catch (error) {
      throw new BadGatewayException((error as Error).message);
    }
    return withCourseNames(result, input.courses, source.curriculum.code);
  }
}

/**
 * 30/11: gắn tên môn vào từng môn của lộ trình và mã chương trình đã dùng để giải.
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

/** Khối sinh viên chọn cho môn, dạng bộ giải và API dùng: id khối, `REQUIRED_BLOCK`, hoặc null (theo chương trình). */
export function countedBlock(sc: Pick<StudentCourse, 'counted_group_id' | 'counted_as_required'>): string | null {
  return sc.counted_as_required ? REQUIRED_BLOCK : sc.counted_group_id;
}
