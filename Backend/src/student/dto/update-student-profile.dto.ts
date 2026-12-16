import { ApiPropertyOptional } from '@nestjs/swagger';
import { IsOptional, IsUUID, Matches, ValidateIf } from 'class-validator';

export class UpdateStudentProfileDto {
  @ApiPropertyOptional({ description: 'ID chương trình đào tạo' })
  @ValidateIf((_dto, value) => value !== undefined)
  @IsUUID()
  curriculum_id?: string;

  @ApiPropertyOptional({ nullable: true, description: 'ID chuyên ngành thuộc chương trình đào tạo' })
  @IsOptional()
  @IsUUID()
  specialization_id?: string | null;

  @ApiPropertyOptional({ nullable: true, example: '261' })
  @IsOptional()
  @Matches(/^[1-9][0-9][123]$/)
  current_semester?: string | null;
}
