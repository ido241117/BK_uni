import {
  Body, Controller, Get, HttpCode, Post, Put, Req,
} from '@nestjs/common';
import { ApiOperation, ApiTags } from '@nestjs/swagger';
import { RateGroup } from '../auth/guards/identity-throttle.guard';
import { SignedIn } from '../auth/decorators/access.decorator';
import { AuthenticatedRequest } from '../auth/types/authenticated-request';
import { PlannerSettingsDto } from './dto/planner-settings.dto';
import { SolvePlanDto } from './dto/solve-plan.dto';
import { PlannerService } from './planner.service';

@ApiTags('Gợi ý lộ trình')
@Controller('plans')
export class PlannerController {
  constructor(private readonly planner: PlannerService) {}

  @Post('solve')
  @HttpCode(200)
  @SignedIn()
  @RateGroup('solve')
  @ApiOperation({ summary: 'Giải lộ trình các kỳ còn lại theo trạng thái môn và kịch bản what-if' })
  solve(@Req() req: AuthenticatedRequest, @Body() dto: SolvePlanDto) {
    return this.planner.solve(req.user.id, dto);
  }

  @Get('settings')
  @SignedIn()
  @ApiOperation({ summary: 'Cài đặt trang Gợi ý đã lưu (ghim, khóa kỳ, nghỉ kỳ, số TC muốn, ưu tiên, mốc)' })
  getSettings(@Req() req: AuthenticatedRequest) {
    return this.planner.getSettings(req.user.id);
  }

  @Put('settings')
  @SignedIn()
  @ApiOperation({ summary: 'Lưu cài đặt trang Gợi ý vào tài khoản (đổi máy vẫn còn)' })
  saveSettings(@Req() req: AuthenticatedRequest, @Body() dto: PlannerSettingsDto) {
    return this.planner.saveSettings(req.user.id, dto.settings, dto.revision);
  }
}
