import { policy } from './planning-policy';
import { BadGatewayException, ServiceUnavailableException } from '@nestjs/common';
import { SolverClient } from '../src/planner/solver.client';
import { buildPlannerInput } from '../src/planner/planner-input';

const input = buildPlannerInput({
  curriculum: { code: 'DEMO', name: 'Demo', cohort: 2025, duration_years: 4,
    min_semester_credits: 1, max_semester_credits: 20 },
  items: [{ course: { id: '1', code: 'CO1001', name: 'Demo', credits: 3 },
    recommended_year: 1, recommended_term: 2 }],
  categories: [], groups: [], relations: [], specializations: [], studentCourses: [], policy, openedSemesters: [],
  profile: { admission_year: null, target_specialization_id: null, current_semester: '251' },
}, {});

describe('SolverClient', () => {
  const previous = process.env;
  beforeEach(() => {
    process.env = { ...previous, SOLVER_URL: 'http://localhost:8010', SOLVER_TOKEN: 'test', SOLVER_API_STYLE: 'versioned' };
  });
  afterEach(() => { process.env = previous; jest.restoreAllMocks(); });

  it('posts the versioned contract and returns a solver timeout unchanged', async () => {
    const result = { status: 'TIMEOUT', solver: 'clingo', semesters: [] };
    const post = jest.spyOn(global, 'fetch').mockResolvedValue(Response.json(result));
    await expect(new SolverClient().run(input, 'clingo')).resolves.toEqual(result);
    const [url, options] = post.mock.calls[0];
    expect(String(url)).toBe('http://localhost:8010/v1/solve');
    expect(JSON.parse(String(options?.body))).toEqual({ solver: 'clingo', version: 1, time_limit: 30, problem: input });
  });

  it('uses the deploy-pods contract and the greedy time limit', async () => {
    process.env.SOLVER_API_STYLE = 'pods';
    const post = jest.spyOn(global, 'fetch').mockResolvedValue(new Response(null, { status: 429 }));
    await expect(new SolverClient().run(input, 'greedy')).rejects.toThrow(ServiceUnavailableException);
    const [url, options] = post.mock.calls[0];
    expect(String(url)).toBe('http://localhost:8010/api/v1/solve/greedy');
    expect(options?.headers).toEqual({ 'Content-Type': 'application/json', 'X-API-Key': 'test' });
    expect(JSON.parse(String(options?.body))).toEqual({ input, time_limit: 5 });
  });

  it('accepts the FEASIBLE status that deploy-pods reports for a complete greedy schedule', async () => {
    process.env.SOLVER_API_STYLE = 'pods';
    const result = { status: 'FEASIBLE', solver: 'greedy', semesters: [{ courses: [{ code: 'CO1001' }] }] };
    jest.spyOn(global, 'fetch').mockResolvedValue(Response.json(result));
    await expect(new SolverClient().run(input, 'greedy')).resolves.toEqual(result);
  });

  it('maps busy and unavailable workers to E5, and rejects invalid results', async () => {
    jest.spyOn(global, 'fetch').mockResolvedValueOnce(new Response(null, { status: 503 }))
      .mockRejectedValueOnce(new Error('disconnected')).mockResolvedValueOnce(Response.json({}));
    const client = new SolverClient();
    await expect(client.run(input, 'cpsat')).rejects.toThrow(ServiceUnavailableException);
    await expect(client.run(input, 'cpsat')).rejects.toThrow('E5');
    await expect(client.run(input, 'cpsat')).rejects.toThrow(BadGatewayException);
  });
});
