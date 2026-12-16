import { PlanningPolicy } from '../src/planner/graduation-policy';

export const thresholds = { internship: 0.65, specialized_project: 0.7, thesis: 0.85 };
export const policy = new PlanningPolicy(thresholds, new Map([
  ['CO3335', 'internship'], ['CO4029', 'specialized_project'], ['CO4337', 'thesis'],
  ['EE4345', 'specialized_project'], ['EE4349', 'thesis'],
]), new Set(['CO4029', 'CO4337', 'EE4345', 'EE4349']));
