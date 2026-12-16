import { ApiProperty, ApiPropertyOptional } from '@nestjs/swagger';
import { ArrayUnique, IsArray, IsOptional, IsString, IsUUID, Matches, MaxLength } from 'class-validator';

export class CreateCourseCategoryDto {
  @ApiProperty({
    example: 'Kinh tế - Chính trị - Xã hội - Luật',
    maxLength: 255,
    description: 'Tên nhóm học phần do admin tự đặt, chỉ mang tính mô tả',
  })
  @IsString()
  @MaxLength(255)
  name!: string;

  @ApiPropertyOptional({ example: 'TOTNGHIEP', nullable: true })
  @IsOptional()
  @Matches(/^[A-Z0-9_]{1,40}$/)
  code?: string | null;

  @ApiPropertyOptional({
    type: [String],
    description: 'Danh sách ID môn (phải thuộc chương trình) để gán vào nhóm',
  })
  @IsOptional()
  @IsArray()
  @ArrayUnique()
  @IsUUID(undefined, { each: true })
  course_ids?: string[];
}
