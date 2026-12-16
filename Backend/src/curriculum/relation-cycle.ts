import { CourseRelationType } from './enum/course-relation-type';

type Edge = { course_code: string; related_course_code: string; type: CourseRelationType };

export function mandatoryCycleEdges(edges: readonly Edge[]): Edge[] {
  const graph = new Map<string, string[]>();
  for (const edge of edges) {
    if (edge.type === CourseRelationType.RECOMMENDED) continue;
    const next = graph.get(edge.course_code) ?? [];
    next.push(edge.related_course_code);
    graph.set(edge.course_code, next);
  }
  return edges.filter(edge => {
    if (edge.type !== CourseRelationType.PREREQUISITE && edge.type !== CourseRelationType.PRIOR) return false;
    const pending = [edge.related_course_code];
    const visited = new Set<string>();
    while (pending.length) {
      const node = pending.pop()!;
      if (node === edge.course_code) return true;
      if (visited.has(node)) continue;
      visited.add(node);
      for (const next of graph.get(node) ?? []) pending.push(next);
    }
    return false;
  });
}

export function findMandatoryCycle(edges: readonly Edge[]): Edge | undefined {
  return mandatoryCycleEdges(edges)[0];
}
