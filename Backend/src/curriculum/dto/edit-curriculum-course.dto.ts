import { ArrayUnique, IsArray, IsOptional, IsUUID } from 'class-validator';
import { UpdateCurriculumCourseDto } from './update-curriculum-course.dto';

export class EditCurriculumCourseDto extends UpdateCurriculumCourseDto {
  @IsOptional()
  @IsArray()
  @ArrayUnique()
  @IsUUID(undefined, { each: true })
  category_ids?: string[];
}

export class EditGraduationConditionDto {
  @IsUUID()
  course_id!: string;

  @IsOptional()
  @IsUUID()
  replace_course_id?: string;
}
