import { BadGatewayException, Injectable, ServiceUnavailableException } from '@nestjs/common';
import { z } from 'zod';
import type { buildPlannerInput } from './planner-input';

const responseSchema = z.looseObject({
  // Pods trả FEASIBLE thay cho OPTIMAL khi bộ giải greedy xếp đủ môn (greedy không chứng minh tối ưu).
  status: z.enum(['OPTIMAL', 'FEASIBLE', 'SAT_NOT_PROVEN_OPTIMAL', 'UNSAT', 'TIMEOUT', 'INPUT_ERROR']),
  solver: z.enum(['cpsat', 'clingo', 'greedy']),
  semesters: z.array(z.looseObject({ courses: z.array(z.looseObject({ code: z.string() })).optional() })),
});
const busy = () => new ServiceUnavailableException('E5 · Bộ giải đang bận hoặc không phản hồi. Vui lòng thử lại sau.');

@Injectable()
export class SolverClient {
  async run(problem: ReturnType<typeof buildPlannerInput>, solver: 'cpsat' | 'clingo' | 'greedy') {
    try {
      // The deploy-pods service selects the solver in the path.
      const pods = process.env.SOLVER_API_STYLE === 'pods';
      const path = pods ? `/api/v1/solve/${solver}` : '/v1/solve';
      const time_limit = pods ? { greedy: 5, cpsat: 40, clingo: 30 }[solver] : solver === 'clingo' ? 30 : 40;
      const headers: Record<string, string> = { 'Content-Type': 'application/json' };
      if (pods) headers['X-API-Key'] = String(process.env.SOLVER_TOKEN);
      else headers.Authorization = 'Bearer ' + process.env.SOLVER_TOKEN;
      const response = await fetch(new URL(path, process.env.SOLVER_URL), {
        method: 'POST',
        headers,
        body: JSON.stringify(pods ? { input: problem, time_limit } : { version: 1, solver, time_limit, problem }),
        signal: AbortSignal.timeout(Number(process.env.SOLVER_TIMEOUT_MS ?? 65000)),
        redirect: 'error',
      });
      if ([429, 503, 504].includes(response.status)) throw busy();
      if (!response.ok) throw new BadGatewayException('Dịch vụ giải từ chối yêu cầu.');
      const result = responseSchema.safeParse(await response.json());
      if (!result.success || result.data.solver !== solver) throw new BadGatewayException('Kết quả giải không hợp lệ.');
      return result.data as Record<string, unknown>;
    } catch (error) {
      if (error instanceof BadGatewayException) throw error;
      if (error instanceof SyntaxError) throw new BadGatewayException('Kết quả giải không hợp lệ.');
      throw busy();
    }
  }
}
