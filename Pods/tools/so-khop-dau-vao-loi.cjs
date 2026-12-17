// So `buildPlannerInput` gốc (Backend/src/planner/planner-input.ts) với bản Python (Pods/backend/pods/core_input.py).
// Đọc file nguồn do tools/so-khop-dau-vao-loi.py ghi, chạy hàm TS, ghi kết quả cạnh đó.
// Chạy qua tools/so-khop-dau-vao-loi.py, không chạy riêng.
const path = require('path');
const fs = require('fs');
const backend = path.resolve(__dirname, '..', '..', 'Backend');
require(path.join(backend, 'node_modules', 'ts-node')).register({
  transpileOnly: true, project: path.join(backend, 'tsconfig.json'),
});
const { buildPlannerInput } = require(path.join(backend, 'src', 'planner', 'planner-input.ts'));

const [, , inFile, outFile] = process.argv;
const cases = JSON.parse(fs.readFileSync(inFile, 'utf8'));
const out = cases.map((c) => JSON.parse(JSON.stringify(buildPlannerInput(c.source, c.dto, new Date(c.today)))));
fs.writeFileSync(outFile, JSON.stringify(out));
console.log(`TS: ${out.length} ca`);
