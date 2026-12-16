import { BadRequestException, Injectable } from '@nestjs/common';
import { InjectRepository } from '@nestjs/typeorm';
import { Repository } from 'typeorm';
import { FOREIGN_KEY_VIOLATION, isPostgresError } from '../common/database/postgres-error';
import { Curriculum } from '../curriculum/entities/curriculum.entity';
import { CurriculumSpecialization } from '../curriculum/entities/curriculum-specialization.entity';
import { UpdateStudentProfileDto } from './dto/update-student-profile.dto';
import { StudentProfile } from './entities/student-profile.entity';

@Injectable()
export class StudentService {
  constructor(
    @InjectRepository(StudentProfile) private readonly profiles: Repository<StudentProfile>,
    @InjectRepository(CurriculumSpecialization) private readonly specializations: Repository<CurriculumSpecialization>,
  ) {}

  // Hồ sơ sinh viên

  /** Hồ sơ của chính mình, trả `null` khi chưa có. */
  findMyProfile(userId: string): Promise<StudentProfile | null> {
    return this.profiles.findOne({ where: { user_id: userId } });
  }

  /** Cập nhật hồ sơ; nếu chưa có thì tạo mới. */
  async saveMyProfile(userId: string, dto: UpdateStudentProfileDto): Promise<StudentProfile> {
    const saved = await this.findMyProfile(userId);
    const curriculumId = dto.curriculum_id ?? saved?.curriculum_id;
    if (!curriculumId) throw new BadRequestException('Hãy chọn chương trình đào tạo.');

    const sameCurriculum = saved?.curriculum_id === curriculumId;
    if (!sameCurriculum && !await this.profiles.manager.existsBy(Curriculum, { id: curriculumId })) {
      throw new BadRequestException('Chương trình đào tạo không tồn tại.');
    }
    const specializationId = dto.specialization_id === undefined
      ? (sameCurriculum ? saved.specialization_id : null)
      : dto.specialization_id;
    if (specializationId && !await this.specializations.exist({
      where: { id: specializationId, curriculum_id: curriculumId },
    })) {
      throw new BadRequestException('Chuyên ngành không thuộc chương trình đào tạo của hồ sơ.');
    }

    const profile = {
      user_id: userId,
      curriculum_id: curriculumId,
      specialization_id: specializationId,
      current_semester: dto.current_semester === undefined ? saved?.current_semester ?? null : dto.current_semester,
    };
    try {
      await this.profiles.upsert(profile, ['user_id']);
      return profile;
    } catch (error) {
      if (isPostgresError(error, FOREIGN_KEY_VIOLATION)) {
        throw new BadRequestException('Chương trình đào tạo hoặc chuyên ngành không tồn tại.');
      }
      throw error;
    }
  }
}
