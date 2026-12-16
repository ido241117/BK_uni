import { IntersectionType, PartialType } from '@nestjs/swagger';
import { CreateCourseDto } from './create-course.dto';

import { ReplaceOpenedSemestersDto } from './replace-opened-semesters.dto';

export class UpdateCourseDto extends IntersectionType(PartialType(CreateCourseDto), PartialType(ReplaceOpenedSemestersDto)) {}
