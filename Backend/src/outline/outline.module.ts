import { Module } from '@nestjs/common';
import { TypeOrmModule } from '@nestjs/typeorm';
import { AuthModule } from '../auth/auth.module';
import { CourseRelation } from '../curriculum/entities/course-relation.entity';
import { CurriculumCourse } from '../curriculum/entities/curriculum-course.entity';
import { Curriculum } from '../curriculum/entities/curriculum.entity';
import { Course } from '../course/entities/course.entity';
import { CourseOutlineRelation } from './entities/course-outline-relation.entity';
import { CourseOutline } from './entities/course-outline.entity';
import { OutlineImportService } from './outline-import.service';
import { OutlineController } from './outline.controller';
import { OutlineService } from './outline.service';

@Module({
  imports: [
    TypeOrmModule.forFeature([
      CourseOutline, CourseOutlineRelation, Course, Curriculum, CurriculumCourse, CourseRelation,
    ]),
    AuthModule,
  ],
  controllers: [OutlineController],
  providers: [OutlineService, OutlineImportService],
  exports: [OutlineService],
})
export class OutlineModule {}
