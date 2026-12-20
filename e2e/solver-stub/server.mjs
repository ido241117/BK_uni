// Solver stub for the end-to-end tests. It stands in for the Pods Solver service and returns prepared
// outcomes instead of solving. The Backend reaches it through its normal SOLVER_URL / SOLVER_TOKEN settings.
//
//   SOLVER_TOKEN=<same token as the Backend> E2E_STUB_PORT=8099 node solver-stub/server.mjs
//
// Solver endpoints (both contracts the Backend can use):
//   POST /v1/solve                    SOLVER_API_STYLE=versioned (default), body { version, solver, time_limit, problem }
//   POST /api/v1/solve/{solver}       SOLVER_API_STYLE=pods, body { input, time_limit }
// Control endpoints used by the tests (no token):
//   POST /__stub/mode  { "mode": "schedule" | "unsat" | "timeout" | "hang" }   choose the next outcomes
//   GET  /__stub/state                                                        mode and number of solve requests
//   POST /__stub/reset                                                        mode=schedule, counters cleared
//
// "schedule" returns a validated roadmap (OPTIMAL) built from the request: remaining curriculum courses in
// recommended order, at most `scenario.max_credits` (else the curriculum maximum) per main semester, after
// their prerequisites. "hang" never answers, so the Backend's own timeout (SOLVER_TIMEOUT_MS) fires.
import { createServer } from 'node:http';
import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const port = Number(process.env.E2E_STUB_PORT ?? 8099);
const token = process.env.SOLVER_TOKEN ?? 'e2e-solver-token-0123456789abcdefghij';
const MODES = new Set(['schedule', 'unsat', 'timeout', 'hang']);
let mode = 'schedule';
let solves = 0;
const hanging = new Set();

const send = (res, status, body) => {
    res.writeHead(status, { 'Content-Type': 'application/json' });
    res.end(JSON.stringify(body));
};

const readJson = req => new Promise((resolve, reject) => {
    let raw = '';
    req.on('data', chunk => { raw += chunk; });
    req.on('end', () => {
        try { resolve(raw ? JSON.parse(raw) : {}); } catch (error) { reject(error); }
    });
    req.on('error', reject);
});

const isSummer = code => String(code).endsWith('3');

/** A feasible schedule for the synthetic curriculum, computed from the planning input the Backend sends. */
export function schedule(problem, solver) {
    const student = problem.student ?? {};
    const scenario = problem.scenario ?? {};
    const done = new Set((student.student_courses ?? [])
        .filter(sc => sc.status === 'completed' || (sc.status === 'in-progress' && scenario.in_progress_results?.[sc.course_code] !== 'fail'))
        .map(sc => sc.course_code));
    const credits = new Map((problem.courses ?? []).map(c => [c.code, c.credits]));
    const conditions = new Set(problem.conditions ?? []);
    const order = (problem.curriculum_courses ?? [])
        .filter(c => !done.has(c.course_code) && !conditions.has(c.course_code))
        .sort((a, b) => (a.recommended_year ?? 99) - (b.recommended_year ?? 99)
            || (a.recommended_term ?? 9) - (b.recommended_term ?? 9) || a.course_code.localeCompare(b.course_code))
        .map(c => c.course_code);
    const prerequisites = new Map();
    for (const r of problem.course_relations ?? []) {
        if (r.type !== 'prerequisite') continue;
        prerequisites.set(r.course_code, [...(prerequisites.get(r.course_code) ?? []), r.related_course_code]);
    }
    const cap = Number(scenario.max_credits ?? problem.rules?.credits_max ?? 18);
    const pinned = new Map((scenario.locked ?? []).map(l => [l.course_code, String(l.semester_code)]));
    const current = String(student.current_semester ?? '');
    const terms = (problem.semesters ?? []).map(String).filter(s => s > current && !isSummer(s)
        && !(scenario.skip_semesters ?? []).includes(s));

    const placed = new Map();
    const load = new Map();
    const put = (code, term) => { placed.set(code, term); load.set(term, (load.get(term) ?? 0) + (credits.get(code) ?? 0)); };
    for (const [code, term] of pinned) if (order.includes(code)) put(code, term);
    for (const code of order) {
        if (placed.has(code)) continue;
        const after = Math.max(-1, ...(prerequisites.get(code) ?? []).filter(p => placed.has(p)).map(p => terms.indexOf(placed.get(p))));
        const term = terms.find((t, i) => i > after && (load.get(t) ?? 0) + (credits.get(code) ?? 0) <= cap);
        if (!term) return { status: 'UNSAT', solver, semesters: [], graduation_semester: null, violations: [],
            infeasible_reason: `Không đủ kỳ để xếp ${code} với trần ${cap} TC.`, infeasible_fixes: [] };
        put(code, term);
    }
    const used = [...new Set(placed.values())].sort();
    return {
        status: 'OPTIMAL',
        solver,
        graduation_semester: used.at(-1) ?? null,
        violations: [],
        warnings: [],
        assumptions: ['E2E solver stub: prepared outcome'],
        credit_rules: { main_max: cap, summer_max: 9 },
        semesters: used.map(term => {
            const codes = [...placed].filter(([, t]) => t === term).map(([code]) => code).sort();
            return {
                semester_code: term,
                credits: codes.reduce((sum, code) => sum + (credits.get(code) ?? 0), 0),
                courses: codes.map(code => ({ code, credits: credits.get(code) ?? 0, reason: 'required', locked: pinned.has(code) })),
            };
        }),
        course_facts: Object.fromEntries(order.map(code => [code, {
            prerequisites: (prerequisites.get(code) ?? []).filter(p => !done.has(p)), corequisites: [], summer: 'history', terms: null,
        }])),
    };
}

function outcome(problem, solver) {
    if (mode === 'unsat') {
        return { status: 'UNSAT', solver, semesters: [], graduation_semester: null, violations: [],
            infeasible_reason: 'E2E stub: không có lộ trình thỏa mọi ràng buộc.', infeasible_fixes: [] };
    }
    if (mode === 'timeout') return { status: 'TIMEOUT', solver, semesters: [], graduation_semester: null, violations: [] };
    return schedule(problem, solver);
}

const server = createServer(async (req, res) => {
    const url = new URL(req.url ?? '/', `http://${req.headers.host}`);
    try {
        if (url.pathname === '/__stub/state' && req.method === 'GET') return send(res, 200, { mode, solves });
        if (url.pathname === '/__stub/reset' && req.method === 'POST') {
            mode = 'schedule';
            solves = 0;
            for (const pending of hanging) pending.destroy();
            hanging.clear();
            return send(res, 200, { mode, solves });
        }
        if (url.pathname === '/__stub/mode' && req.method === 'POST') {
            const body = await readJson(req);
            if (!MODES.has(body.mode)) return send(res, 400, { error: `mode must be one of ${[...MODES].join(', ')}` });
            mode = body.mode;
            return send(res, 200, { mode, solves });
        }
        const pods = /^\/api\/v1\/solve\/(cpsat|clingo|greedy)$/.exec(url.pathname);
        if (req.method === 'POST' && (url.pathname === '/v1/solve' || pods)) {
            const auth = pods ? req.headers['x-api-key'] : String(req.headers.authorization ?? '').replace(/^Bearer /, '');
            if (auth !== token) return send(res, 401, { error: 'invalid token' });
            const body = await readJson(req);
            solves += 1;
            if (mode === 'hang') {
                hanging.add(res);
                res.on('close', () => hanging.delete(res));
                return undefined; // never answer
            }
            const solver = pods ? pods[1] : body.solver;
            return send(res, 200, outcome(pods ? body.input : body.problem, solver));
        }
        return send(res, 404, { error: 'not found' });
    } catch (error) {
        return send(res, 400, { error: String(error) });
    }
});

if (process.argv[1] && fileURLToPath(import.meta.url) === resolve(process.argv[1])) {
    server.listen(port, '127.0.0.1', () => console.log(`E2E solver stub on http://127.0.0.1:${port} (mode=${mode})`));
}
export { server };
