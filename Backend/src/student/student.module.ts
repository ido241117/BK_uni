import { Module } from '@nestjs/common';
import { TypeOrmModule } from '@nestjs/typeorm';
import { AuthModule } from '../auth/auth.module';
import { CurriculumSpecialization } from '../curriculum/entities/curriculum-specialization.entity';
import { StudentCourseResult } from './entities/student-course-result.entity';
import { StudentProfile } from './entities/student-profile.entity';
import { StudentCourseController } from './student-course.controller';
import { StudentProfileController } from './student-profile.controller';
import { StudentProgressService } from './student-progress.service';
import { StudentService } from './student.service';

@Module({
  imports: [
    TypeOrmModule.forFeature([
      StudentProfile, StudentCourseResult, CurriculumSpecialization,
    ]),
    AuthModule,
  ],
  controllers: [
    StudentProfileController,
    StudentCourseController,
  ],
  providers: [StudentService, StudentProgressService],
  exports: [StudentService, StudentProgressService],
})
export class StudentModule {}
