import { applyDecorators, ExecutionContext, Inject, Injectable, SetMetadata, UnauthorizedException } from '@nestjs/common';
import { Throttle, ThrottlerGuard } from '@nestjs/throttler';
import { createHash } from 'node:crypto';
import type { Request } from 'express';
import { JwtAuthGuard } from './jwt-auth.guard';
import type { RequestUser } from '../strategies/jwt.strategy';

const limits = { signin: 10, solve: 10, excel: 10, adminImport: 60 };
const bucket = Symbol('rate-group');

export function RateGroup(group: keyof typeof limits) {
  return applyDecorators(
    SetMetadata(bucket, group),
    Throttle({ default: { limit: limits[group], ttl: 60000 } }),
  );
}

@Injectable()
export class IdentityThrottleGuard extends ThrottlerGuard {
  @Inject(JwtAuthGuard) private readonly session!: JwtAuthGuard;

  async canActivate(context: ExecutionContext): Promise<boolean> {
    // Global guards run before the route's authentication guard.
    const request = context.switchToHttp().getRequest<Request>();
    if (request.headers.cookie?.includes('accessToken=')) {
      try {
        await this.session.canActivate(context);
      } catch (error) {
        if (!(error instanceof UnauthorizedException)) throw error;
      }
    }
    return super.canActivate(context);
  }

  protected async getTracker(req: { user?: RequestUser; body?: { email?: unknown } }): Promise<string> {
    if (req.user?.id) return 'user:' + req.user.id;
    const email = req.body?.email;
    return typeof email === 'string' && email.trim() ? 'email:' + email.trim().toLowerCase() : 'anonymous';
  }

  protected generateKey(context: ExecutionContext, tracker: string, name: string): string {
    const group = this.reflector.getAllAndOverride<string>(bucket, [context.getHandler(), context.getClass()]);
    return createHash('sha256').update([name, group ?? 'general', tracker].join(':')).digest('hex');
  }
}
