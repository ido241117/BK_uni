# Mô hình CP-SAT của bộ xếp lộ trình

Viết dần từng mục. Mỗi công thức có dẫn chiếu tới dòng code trong `planner/solvers/cpsat.py`.
Số liệu minh họa lấy từ hai ca chạy thật: `toy-base` (đồ chơi) và `ca thật` (đầu vào thật của web, KHMT 2023; không đưa vào repo).

## F1. Tập hợp và biến

### Tập hợp (dữ liệu, cố định trước khi giải)

| Ký hiệu | Ý nghĩa | Code | toy-base | ca thật |
|---|---|---|---|---|
| $T = \{1..n\}$ | các kỳ sẽ xếp, đánh số theo thứ tự thời gian | `sems`, dòng 56–59 | 3 kỳ (262, 271, 272) | 11 kỳ (262 → 293, có kỳ hè) |
| $C$ | môn thuộc chương trình | `credits`, dòng 61 | 14 | 96 |
| $P \subseteq C$ | môn đã đạt, **cộng môn đang học được giả định đậu** | `passed`, dòng 66–72 | 5 | 48 |
| $O = C \setminus P$ | môn chưa đạt, là môn solver được phép xếp | `open_courses`, dòng 77 | 9 | 48 |
| $cr_c$ | số tín chỉ của môn $c$ | `credits[c]` | | |

Giả định "đậu/rớt" của môn đang học (what-if) tác động vào đúng chỗ này: nó quyết định môn đó thuộc $P$ hay $O$.

### Biến quyết định (solver tự chọn giá trị)

$$x_{c,i} \in \{0,1\} \quad \forall c \in O,\ i \in T \qquad \text{(dòng 78)}$$

Giá trị $x_{c,i} = 1$ nghĩa là học môn $c$ ở kỳ $i$. Số biến bằng $|O| \times |T|$: toy-base có 27 biến, ca thật có **528 biến**.

### Biểu thức dẫn xuất (không phải biến mới, chỉ là cách viết gọn)

| Ký hiệu | Công thức | Ý nghĩa | Code |
|---|---|---|---|
| $taken_c$ | $\sum_{i \in T} x_{c,i}$ | môn $c$ có được xếp không (0/1) | `taken`, dòng 79 |
| $done_c$ | $1$ nếu $c \in P$, ngược lại $taken_c$ | đến lúc ra trường, môn $c$ có đạt không | `done`, dòng 97–98 |
| $before_{c,i}$ | $\sum_{j < i} x_{c,j}$ | môn $c$ đã học **trước** kỳ $i$ chưa | `before`, dòng 100–104 |

### Luật đầu tiên: mỗi môn học tối đa một lần

$$taken_c = \sum_{i \in T} x_{c,i} \le 1 \quad \forall c \in O \qquad \text{(dòng 80–81)}$$

Giả định ngầm: mọi môn xếp trong tương lai đều đậu. Ngoại lệ là what-if "giả định rớt" (`assumed_fail`): lần rớt được tính riêng, ngoài biến $x$ (dòng 89).
