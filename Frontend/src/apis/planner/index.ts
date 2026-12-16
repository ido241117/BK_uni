import { queryMethod } from '@/config/query-method';
import type {
    PlanResult, SolvePlanPayload,
} from '@/types';

/** Bộ giải có thể chạy tới vài chục giây (Clingo); chờ lâu hơn mặc định. */
const SOLVE_TIMEOUT_MS = 2 * 60_000;

export const solvePlan = (payload: SolvePlanPayload) =>
    queryMethod.post<PlanResult>('/plans/solve', payload, { timeout: SOLVE_TIMEOUT_MS });

export interface PlannerState { settings: Record<string, unknown> | null; revision?: string }
export const getPlannerSettings = () => queryMethod.get<PlannerState>('/plans/settings');
export const savePlannerSettings = (settings: Record<string, unknown>, revision?: string) =>
    queryMethod.put<PlannerState>('/plans/settings', { settings, revision });
