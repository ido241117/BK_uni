import { APP_GUARD } from '@nestjs/core';
import { IdentityThrottleGuard } from './auth/guards/identity-throttle.guard';
import { Module } from '@nestjs/common';
import { ConfigModule, ConfigService } from '@nestjs/config';
import { ThrottlerModule } from '@nestjs/throttler';
import { TypeOrmModule } from '@nestjs/typeorm';
import { AnalyticsModule } from './analytics/analytics.module';
import { AuthModule } from './auth/auth.module';
import { CurriculumModule } from './curriculum/curriculum.module';
import { OutlineModule } from './outline/outline.module';
import { PlannerModule } from './planner/planner.module';
import { StudentModule } from './student/student.module';
import { validateEnvironment } from './config/environment';
import { getDatabaseOptions } from './database/database-options';
import { entities } from './database/entities';

@Module({
  imports: [
    ConfigModule.forRoot({ isGlobal: true, validate: validateEnvironment }),
    TypeOrmModule.forRootAsync({
      inject: [ConfigService],
      useFactory: (config: ConfigService) => ({
        ...getDatabaseOptions({
          DB_HOST: config.get('DB_HOST'),
          DB_PORT: config.get('DB_PORT'),
          DB_USERNAME: config.get('DB_USERNAME'),
          DB_PASSWORD: config.get('DB_PASSWORD'),
          DB_NAME: config.get('DB_NAME'),
          DB_SCHEMA: config.get('DB_SCHEMA'),
          DB_SSL_MODE: config.get('DB_SSL_MODE'),
        }),
        entities,
      }),
    }),
    ThrottlerModule.forRoot([{ ttl: 60000, limit: 120 }]),
    AuthModule,
    CurriculumModule,
    StudentModule,
    OutlineModule,
    PlannerModule,
    AnalyticsModule,
  ],
  providers: [{ provide: APP_GUARD, useClass: IdentityThrottleGuard }],
})
export class AppModule {}
