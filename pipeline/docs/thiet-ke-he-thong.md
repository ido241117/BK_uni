# Phân tích và thiết kế hệ thống gợi ý lộ trình học (bản làm việc)

**Ngày:** 30/11/2026. **Model tham chiếu:** CP-SAT ở nhánh `research-pipeline` (`11eed81`), file
`pipeline/planner/solvers/cpsat.py`. Nhánh `feature/goi-y-hoc-phan` (`42c1f77`) có thân CP-SAT giống
hệt; Pods có model riêng, chưa dùng ở đây.

Nhãn trạng thái dùng trong file:
**[Có]** code tồn tại · **[Đã chạy]** đã chạy lại và xem kết quả · **[Đề xuất]** thiết kế, chưa làm ·
**[Chưa]** chưa có, không được nói là có.

```
 myBK (PDF/Excel) ─► planner.mybk ─► tiến độ ┐
 DB CTĐT: môn, khối, quan hệ, lịch sử mở ────┼─► buildPlannerInput ─► input.json
 What-if (JSON từ trang Gợi ý) ──────────────┘                            │
                                                                          ▼
                          HỘP ĐEN  python -m planner.cli --solver cpsat
                          enrich → normalize → CP-SAT → gán khối → validator
                                                                          │
                                                   output.json ◄──────────┘
                                                        └─► trang Gợi ý vẽ lộ trình
```

---

## 3. Đầu vào: cần gì, từ đâu, cấu trúc ra sao

### 3.1 Ba nguồn, ba thời điểm

| Nguồn | Khi nào | Dạng | Code | Độ tin cậy |
|---|---|---|---|---|
| Tiến độ myBK | Một lần, khi sinh viên upload | PDF "Tiến độ hoàn thành CTĐT" hoặc Excel "Môn học CTĐT" | `planner/mybk.py` (feature), `POST /planner/mybk/import` | Cao cho môn đã đạt; file không ghi ra đĩa **[Có]** |
| CTĐT trong DB | Có sẵn, ít đổi | Bảng môn, khối, quan hệ, lịch sử mở | `Backend/src/planner/planner-input.ts` (feature) | Trung bình: quan hệ và khối chưa xác minh cho mọi CTĐT **[Có]** |
| What-if | Mỗi lần bấm "Giải" | JSON nhỏ | `Frontend/src/pages/recommendations/scenario.ts` (feature) | Là **giả định** của sinh viên, không phải sự thật **[Có]** |

### 3.2 Hợp đồng `input.json` (cổng vào của hộp đen)

| Khóa | Ý nghĩa | Solver dùng để |
|---|---|---|
| `curriculum` | Mã CTĐT, khóa | Chọn luật năm học, ngưỡng |
| `semesters` | Danh sách kỳ trong tầm lập kế hoạch (vd `262`, `271`) | Tạo chỉ số kỳ `i` |
| `courses` | Mã môn, tín chỉ | Tập môn `C`, tham số `cr(c)` |
| `curriculum_courses` | Môn nào thuộc CTĐT | Lọc môn ngoài CTĐT |
| `course_relations` | `prerequisite`, `corequisite`, `recommended`, `prior` | Ràng buộc thứ tự (`prior` đang bị bỏ, quyết định 18/11) |
| `course_groups` | Khối bắt buộc / tự chọn / tự do, số TC hoặc số môn cần | Ràng buộc tốt nghiệp |
| `offerings` | Bản ghi `not-offered` / `confirmed` theo kỳ | Chặn môn ở kỳ |
| `rules` | Cờ chính sách, vd `pins_absolute` | Bật/tắt cách xử lý ghim |
| `student` | Kỳ hiện tại, từng môn: `completed`, `failed`, `in-progress` | Tập môn đã đạt, môn cần học lại |
| `scenario` | What-if: `in_progress_results`, `locked`, `not_offered`, `summer_opt_in`, `skip_semesters`, `semester_targets`, `assumed_fail`, `offered`, `free_choices`, `preferences`, `graduate_by` | Thêm/bớt ràng buộc và đổi thứ tự ưu tiên |
| `previous_plan` | `{môn: kỳ}` của lần giải trước | Mục tiêu ổn định S3, và `diff_vs_previous` |

Ví dụ chạy được: `.run/input.json` (sinh viên giả 14 môn, dựng từ `instances/toy`). **[Đã chạy]**

### 3.3 Dữ liệu thiếu hoặc lệch: thiết kế xử lý

| Tình huống | Hiện tại | Nên là |
|---|---|---|
| Môn không có quan hệ tiên quyết trong DB | Coi như không có ràng buộc; liệt kê vào `unverified_prerequisites` | Giữ, và hiện cảnh báo rõ trên giao diện |
| Quan hệ suy ra từ CTĐT khác | Không dùng khi giải (quyết định 19/11) | Giữ |
| `not_offered` trỏ môn đã đạt hoặc kỳ ngoài tầm | **Bỏ qua mà không báo** (`cpsat.py:159-162`) | Báo `INPUT_ERROR` hoặc cảnh báo **[Đề xuất]** |
| Lịch sử mở môn | Ưu tiên mềm OH khi bật `offering_soft` | Giữ: lịch sử không phải xác nhận mở lớp |

---

## 4. Đầu ra: ý nghĩa từng trường

| Trường | Ý nghĩa | Lưu ý khi giải thích |
|---|---|---|
| `status` | Xem bảng 4.1 | Quyết định cách đọc mọi trường còn lại |
| `semesters[]` | Mỗi kỳ: `semester_code`, `credits`, `courses[]` | Kỳ rỗng không xuất hiện |
| `courses[].reason` | `required`, `retake`, `elective`… | Vì sao môn có trong lộ trình |
| `courses[].locked` | Sinh viên ghim | |
| `courses[].block`, `slot` | Môn lấp khối nào; `slot=true` là ô do solver tự chọn, sinh viên có thể đổi | Gán khối làm **sau** khi giải (`cli._allocate_blocks`) |
| `graduation_semester` | Kỳ cuối có môn | Là "hoàn thành phần được mô hình hóa", **không** phải xét tốt nghiệp |
| `violations` | Lỗi validator độc lập tìm thấy | Rỗng = hợp lệ theo luật validator hiểu |
| `warnings`, `unverified_prerequisites` | Chỗ dữ liệu chưa chắc | |
| `diff_vs_previous` | Môn đổi kỳ so với lần trước | Cốt lõi của what-if |
| `infeasible_reason` | Gợi ý gỡ khi vô nghiệm | |
| `solve_ms` | Thời gian giải | |

### 4.1 Status

| Status | CP-SAT gốc | Nghĩa | Nói với sinh viên |
|---|---|---|---|
| `OPTIMAL` | `OPTIMAL` | Có nghiệm và **chứng minh** không có nghiệm tốt hơn theo mục tiêu đã khai báo | "Phương án tốt nhất theo các ưu tiên bạn chọn" |
| `SAT_NOT_PROVEN_OPTIMAL` | `FEASIBLE` | Có nghiệm hợp lệ, hết giờ trước khi chứng minh tối ưu | "Phương án hợp lệ, có thể còn tốt hơn" |
| `UNSAT` | `INFEASIBLE` | Chứng minh **không có** phương án thỏa mọi luật cứng | "Các giả định mâu thuẫn" + gợi ý gỡ |
| `TIMEOUT` | `UNKNOWN` | Hết giờ, chưa tìm được gì, **chưa chứng minh vô nghiệm** | Khác UNSAT, không được nói "không thể" |
| `INPUT_ERROR` | — | Dữ liệu sai trước khi giải | |

Ví dụ: ca toy ra `OPTIMAL`, tốt nghiệp `271`, `violations=[]`. **[Đã chạy]**

---

## 5. Biến đổi: từ luật trường thành mô hình

### 5.1 Các tầng bên trong hộp đen (`planner/cli.py: run`)

1. **enrich**: gắn quan hệ từ bản chụp, rồi bỏ quan hệ suy ra.
2. **normalize**: đổi hình dạng dữ liệu (không chứa luật), ghi môn đang học giả định đậu.
3. **solver**: dựng model CP-SAT và giải.
4. **gán khối**: mỗi môn tự chọn lấp yêu cầu nào.
5. **validator** (`evaluation/validate.py`): kiểm tra lại bằng Python thuần, **cố ý không dùng chung luật** với solver, để lỗi của solver không tự xác nhận chính nó.
6. **diff và cảnh báo**.

### 5.2 Ký hiệu

- `C`: môn chưa đạt; `P`: môn đã đạt (kể cả đang học giả định đậu).
- `I = {1..n}`: các kỳ trong tầm; `cr(c)`: tín chỉ môn c.
- **Biến quyết định:** `x[c,i] ∈ {0,1}`, bằng 1 nếu môn c xếp vào kỳ i (`cpsat.py:78`).
- Biến phụ: `taken(c) = Σᵢ x[c,i]`; `done(c) = 1` nếu c ∈ P, ngược lại `taken(c)`; `load(i) = Σ_c cr(c)·x[c,i]`; `used(i)` kỳ i có môn; `last` kỳ cuối có môn.
- `before(r,i) = Σ_{j<i} x[r,j]` (học trước kỳ i).

### 5.3 Luật cứng: luật → công thức → code

| # | Luật (nguồn) | Công thức | Code `cpsat.py` |
|---|---|---|---|
| H1 | Mỗi môn học nhiều nhất một lần | `taken(c) ≤ 1` | 80-81 |
| H2 | Môn bắt buộc phải xong | `done(c) = 1` | 126-129 |
| H3 | Khối tự chọn đủ TC / số môn | `Σ cr(c)·done(c) ≥ TC_g`; `Σ done(c) ≥ N_g` | 130-133 |
| H4 | Ô tự chọn tự do, bù phần dư khối | `Σ done + excess ≥ số ô × TC/ô` | 108-125 |
| H5 | Tiên quyết: đạt **kỳ trước** (QĐ 285 Đ2) | `x[c,i] ≤ before(r,i)` | 141-144 |
| H6 | Song hành: trước **hoặc cùng kỳ** | `x[c,i] ≤ before(r,i) + x[r,i]` | 145-148 |
| H7 | Môn không mở (dữ liệu + what-if) | `x[c,i] = 0` | 157-162 |
| H8 | Rớt ở kỳ f thì học lại sau f | `x[c,i] = 0, ∀i ≤ f` | 163-166 |
| H9 | Ghim | `x[c,i] = 1` | 167+ |
| H10 | Năm học theo TC tích lũy (QĐ 285 Đ24) | `x[c,i] ⇒ tíchlũy(<i) ≥ ngưỡng` | ~200-213 |
| H11 | Hè tắt thì không xếp (trừ thực tập) | `x[c,i] = 0` | 215-218 |
| H12 | Môn tốt nghiệp đủ TC tích lũy (QĐ 285 Đ15.5) | `x[g,i] ⇒ tíchlũy(<i) ≥ need` | 220-226 |
| H13 | Trần TC mỗi kỳ | `load(i) ≤ cap(i)` | 230-241 |
| H14 | Sàn TC mỗi kỳ, trừ kỳ cuối | `used_after(i) ⇒ load(i) ≥ min` | 247-254 |

`pins_absolute`: khi bật, ô (môn, kỳ) được ghim được miễn các luật H5, H6, H7, H10–H12 (hàm `free`, 93-95); validator báo thành cảnh báo thay vì lỗi.

**Luật model chưa có, ASP có** (xem `docs/CONSTRAINTS.md`): thực tập chiếm luôn kỳ sau (`fills_next`, H7 ở ASP), tổng TC đúng 128, không học dư, học phí và ngân sách.

### 5.4 Mục tiêu: ưu tiên theo thứ tự từ điển

Mỗi mục `k` có cận trên `ub_k`. Trọng số mục `k` = tích `(ub_j + 1)` của các mục thấp hơn. Vì vậy mục cao **luôn thắng** mục thấp, dù mục thấp lớn đến đâu (`cpsat.py:306-352`).

| Mã | Tối thiểu hóa | Ý nghĩa |
|---|---|---|
| ST | Lệch số TC sinh viên muốn từng kỳ | Luôn đứng đầu khi có |
| S1 | `last` | Ra trường sớm |
| S6 | Số lần phá "khuyến nghị học trước" | Khuyến nghị là mềm |
| S4 | Môn sinh viên muốn mà không xếp | |
| S2 | Tổng TC học | Không học dư |
| S5 | Tải kỳ nặng nhất | Cân bằng |
| S3 | Môn đổi kỳ so với `previous_plan` | Ổn định giữa các lần what-if |
| S7, S9, S10 | Lệch tải hè, môn chuyên ngành vào hè, TC hè | Chỉ khi bật hè |
| S8 | Lệch khoảng tải đẹp | |
| S11 | Kỳ chính thiếu so với 11 TC chung | |
| OH | Xếp vào loại kỳ môn chưa từng mở | Lịch sử, không phải luật |

Thứ tự mặc định và thứ tự do sinh viên sắp: `facts.preference_order`.

### 5.5 Ví dụ tay (ca toy)

CS401 cần CS301 **và** CS302. Kỳ đầu còn xếp được là 262. Theo H5: `x[CS401,262] ≤ before(CS301,262) = 0`. Vậy CS401 sớm nhất là 271; S1 kéo `last` về 271. Kết quả chạy khớp: 262 = {CS301, CS302, MA102}, 271 = {CS401, EL302, EL304, MA201}. **[Đã chạy]**

---

## 6. Solver: ai làm gì

| Phần | Ai làm |
|---|---|
| Chọn biến, viết luật, chọn thứ tự ưu tiên | **Nhóm** (`cpsat.py`) |
| Đọc dữ liệu, chuẩn hóa, gán khối, validator, giao diện | **Nhóm** |
| Tìm giá trị cho `x`, chứng minh tối ưu / vô nghiệm | **OR-Tools CP-SAT** (thư viện của Google) |

CP-SAT hoạt động ở mức ý tưởng:
1. **Presolve**: rút gọn model trước khi tìm (bỏ biến bị ép bằng 0, gộp ràng buộc).
2. **Propagation**: gán một biến thì suy ra hệ quả. Ví dụ đặt CS301 vào 262 thì `x[CS401,262]` bị ép bằng 0.
3. **Tìm kiếm + học xung đột** (CDCL / lazy clause generation): gặp mâu thuẫn thì ghi lại "mệnh đề" giải thích vì sao, để không lặp lại nhánh sai.
4. **Cận dưới** từ nới lỏng tuyến tính (LP): khi nghiệm tốt nhất bằng cận dưới thì `OPTIMAL`.

Thông số đang dùng: `time_limit` 30 giây (web 20), `num_workers = 1` để kết quả lặp lại được và so sánh công bằng (`cpsat.py:356`). Đổi lại, solver không chạy song song nhiều chiến lược.

---

## 7. Vì sao chọn cách này: khảo sát phương pháp

### 7.1 Tiêu chí (rút từ bài toán)

1. Luật cứng nhiều và bắt buộc đúng (tiên quyết, khối, tín chỉ).
2. Có thứ tự ưu tiên rõ.
3. Phải nói được "**không thể**" (vô nghiệm) và vì sao.
4. What-if: đổi một giả định, giải lại trong vài giây.
5. Giải thích và kiểm tra được.

### 7.2 So sánh

| Cách | Đúng luật | Tối ưu / chứng minh | Vô nghiệm | Tốc độ what-if | Ở project |
|---|---|---|---|---|---|
| Theo kế hoạch giảng dạy tĩnh | Chỉ khi đi đúng kế hoạch | Không | Không | — | Baseline trong `synthetic/` **[Có]** |
| Tham lam theo luật | Dễ kẹt | Không | Không | Nhanh | **[Chưa]** |
| MILP (vd Gurobi, CBC) | Có | Có | Có | Tốt | **[Chưa]**; CP-SAT đã gồm phần LP |
| **CP-SAT** | Có (luật đã mô hình hóa) | Có | Có | Vài giây trên ca thật | **[Có]**, model chính |
| ASP / Clingo | Có | Có, theo mức ưu tiên | Có | Phụ thuộc grounding | **[Có]** `planner/solvers/asp/` |
| GA / metaheuristic | Phạt vi phạm, không đảm bảo | Không chứng minh | Không phân biệt được | Tùy | **[Chưa]** |
| LLM trực tiếp | Không đảm bảo | Không | Không | Chậm, tốn phí | **[Chưa]** |
| LLM + solver/validator | Theo solver | Theo solver | Theo solver | | Hướng giải thích **[Đề xuất]** |

**Kết luận chọn CP-SAT:** đáp ứng cả 5 tiêu chí; miễn phí; Python; đã có sẵn ASP để đối chiếu chéo. GA và LLM chỉ đưa vào phần khảo sát lý thuyết, trừ khi thầy yêu cầu thực nghiệm.

**Tài liệu cần đọc và trích** (đọc rồi mới trích, không trích theo trí nhớ): tài liệu OR-Tools CP-SAT; Gebser và cộng sự, *Answer Set Solving in Practice* (2012); Ohrimenko, Stuckey, Codish, "Propagation via lazy clause generation" (*Constraints*, 2009); các bài "course planning / degree planning" với constraint programming. **[Chưa đọc]**

---

## 8. Insight có bằng chứng

| # | Insight | Bằng chứng | Trạng thái | Hệ quả thiết kế |
|---|---|---|---|---|
| I1 | `OPTIMAL` chỉ tối ưu **theo model**, không đảm bảo đúng quy chế | Pilot 20 sinh viên: CP-SAT 20/20 OPTIMAL, validator từ chối 20/20 vì thiếu luật `fills_next` (`synthetic/README.md`) | Tài liệu ghi lại, chưa chạy lại | Luôn chạy validator độc lập; thêm `fills_next` vào CP-SAT |
| I2 | Thứ tự mục tiêu quyết định kết quả | Pods: 18 TC ra 15+3 thay vì 18+0 do phạt kỳ rỗng (`Pods/docs/2026-11-28-...`) | Đã chạy ở Pods | Cho sinh viên sắp ưu tiên (đã có ở feature) |
| I3 | Thiếu dữ liệu ≠ không có ràng buộc; có chỗ bị bỏ qua mà không báo | `not_offered` sai kỳ bị bỏ (`cpsat.py:159-162`); `unverified_prerequisites` | Đã đọc code | Báo lỗi đầu vào thay vì bỏ qua |
| I4 | Cùng nhu cầu có ở lớp này nhưng chưa tới lớp kia | Pods có "không mở" ở lõi, giao diện chưa gửi | Đã đọc code | Lần theo toàn luồng UI → solver khi test |
| I5 | Hai solver "cùng input" vẫn khác luật | CP-SAT thiếu fills_next, 128 TC đúng, học phí so với ASP | Đã đọc code | So sánh chỉ hợp lệ sau khi thống nhất luật |

---

## 9. Đánh giá: câu hỏi, metric, protocol

### 9.1 Câu hỏi đánh giá

- **RQ1 (đúng):** phương án có hợp lệ theo luật đã mô hình hóa không?
- **RQ2 (tốt):** so với đi theo kế hoạch giảng dạy (baseline), có ra trường sớm hơn hoặc tải đều hơn không?
- **RQ3 (what-if):** đổi một giả định thì giải lại nhanh không, và lộ trình thay đổi ít, đúng chỗ không?
- **RQ4 (so solver):** CP-SAT và ASP trên **cùng luật** khác nhau thế nào về thời gian và trạng thái?
- **RQ5 (người dùng):** sinh viên có hiểu và dùng được không? **[Đề xuất, cho đồ án tốt nghiệp]**

### 9.2 Metric

| Nhóm | Metric | Cách đo | Có sẵn? |
|---|---|---|---|
| Đúng | % phương án `violations = []` | `evaluation/validate.py` | **[Có]** |
| Đúng | % ca khớp đáp án xếp tay | Ca K có đáp án (`planner/tests/test_cases_k.py`) | **[Có]** |
| Đúng | Đầy đủ: lộ trình + môn đã đạt có đủ yêu cầu tốt nghiệp | `<plan>_complete` | **[Có]** `evaluation/cohort` |
| Tốt | Kỳ ra trường, số kỳ còn lại | So với baseline, cùng trạng thái xuất phát | **[Có]** `remaining_minus_baseline` |
| Tốt | Độ lệch tải, % kỳ trong khoảng đẹp, số kỳ hè | | **[Có]** |
| What-if | Thời gian giải lại (`solve_ms`) | Trung vị, p95 | **[Có]** trường dữ liệu |
| What-if | Độ ổn định: số môn đổi kỳ (`diff_vs_previous`) | Mỗi lần đổi một giả định | **[Có]** trường dữ liệu, chưa tổng hợp |
| Solver | Phân bố status, thời gian tới nghiệm đầu, khoảng cách tối ưu | Cùng ca, cùng giới hạn giờ | **[Có]** một phần `evaluation/compare.py` |
| Dữ liệu | % môn có quan hệ đã xác minh, % CTĐT dùng được | Đối chiếu nguồn | **[Chưa]** |
| Người dùng | Thời gian hoàn thành tác vụ, số lỗi, SUS | Thử nghiệm 5–8 sinh viên | **[Chưa]** |

### 9.3 Protocol tối thiểu cho CO4029

1. **Bộ ca:** (a) 10–15 ca nhỏ có đáp án tay; (b) sinh viên mô phỏng từ `synthetic/` (đã có 200 sinh viên, seed 1); (c) 1 ca thật đã ẩn danh, chỉ báo số tổng hợp.
2. **What-if:** mỗi ca chạy gốc + từng kịch bản E1–E12, mỗi lần đổi **một** yếu tố.
3. **Điều kiện cố định:** cùng máy, `num_workers=1`, cùng giới hạn giờ, ghi phiên bản Python, OR-Tools, Clingo, commit.
4. **So CP-SAT–ASP:** chỉ sau khi thống nhất luật (ít nhất `fills_next`); nếu chưa thì báo cáo là "khác model", không xếp hạng.
5. **Mối đe dọa tính hợp lệ:** dữ liệu mô phỏng không đại diện sinh viên thật; validator dùng chung `normalize`; luật hiểu sai thì cả solver và validator cùng sai.

---

## 10. Giá trị hiện tại và hướng phát triển

| | Hiện tại (CO4029) | Đồ án tốt nghiệp |
|---|---|---|
| **Nghiệp vụ** | Web BK_uni: nhập tiến độ myBK, gợi ý lộ trình, what-if (T51–T65 code xong 23/11, **chưa bấm thử T66**) | Pods: lưu và so sánh nhiều bản nháp, kéo thả, nhiều CTĐT, thử với sinh viên thật (RQ5) |
| **Kỹ thuật** | Model CP-SAT theo QĐ 285, ASP đối chiếu, validator độc lập, bộ đọc myBK, hạ tầng mô phỏng | Một lõi chung có hợp đồng rõ; thêm luật còn thiếu (fills_next, học phí); giải thích vô nghiệm tốt hơn; Pods gọi lõi này |
| **Nghiên cứu** | Insight I1–I5, protocol đề xuất | Chạy protocol đầy đủ; so CP-SAT–ASP cùng luật; tùy thầy: GA/LLM làm baseline |
| **Dữ liệu** | Một mẫu đối chiếu 18/18 khối, 95/95 cặp khối–môn | Xác minh và phiên bản hóa quan hệ cho nhiều CTĐT |

### Lộ trình từng bước (mỗi bước một đầu ra)

1. Bấm thử web feature (T66), quay video làm demo dự phòng.
2. Chạy lại ca toy + một what-if, lưu input/output làm bằng chứng. *(đang làm)*
3. Sửa I3: `not_offered` sai thì báo lỗi; chạy trước/sau.
4. Thêm `fills_next` vào CP-SAT; chạy lại pilot 20 sinh viên, kỳ vọng validator chấp nhận.
5. Chạy protocol 9.3 (a)+(b), điền bảng metric.
6. Viết báo cáo theo mục 3–10 của file này.
