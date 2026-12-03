import { Controller, Get, Req } from '@nestjs/common';
import { ApiOperation, ApiTags } from '@nestjs/swagger';
import { SignedIn } from '../auth/decorators/access.decorator';
import { AuthenticatedRequest } from '../auth/types/authenticated-request';
import { AnalyticsService } from './analytics.service';

@ApiTags('Phân tích học tập')
@Controller('analytics')
export class AnalyticsController {
  constructor(private readonly analytics: AnalyticsService) {}

  @Get('me')
  @SignedIn()
  @ApiOperation({ summary: 'Chỉ số học tập của tài khoản đang đăng nhập: GPA, phân bố điểm, tín chỉ theo kiểu môn, '
    + 'mốc tốt nghiệp, khối lượng kỳ đang học, môn còn nợ, môn nút thắt' })
  me(@Req() req: AuthenticatedRequest) {
    return this.analytics.forUser(req.user.id);
  }
}
