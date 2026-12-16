import { ApiProperty, ApiPropertyOptional } from '@nestjs/swagger';
import { IsObject, IsOptional, IsUUID } from 'class-validator';

export class PlannerSettingsDto {
  @ApiPropertyOptional({description:'Phiên bản trả về từ lần đọc hoặc lưu gần nhất'})
  @IsOptional() @IsUUID()
  revision?: string;

  @ApiProperty({ description: 'Cài đặt trang Gợi ý (object, tối đa 200 KB khi đổi sang JSON)' })
  @IsObject()
  settings!: Record<string, unknown>;
}
