# Student progress records in the database (tiến độ học tập)

Extracted read-only from the `bk_uni` schema of the project database (Supabase) on 2026-12-02.
Source table: `bk_uni.student_progress_imports.data` — the parsed myBK *tiến độ học tập* export each user uploaded.
Emails, user UUIDs, phone, address and birth date are deliberately left out. `user` below is the first 8 hex chars of the user id.

The export is organised by curriculum block (BB = bắt buộc, TC = tự chọn), not by term, so no semester per course is available here.
For hand-written per-term records see [REAL-STUDENT-RECORD.md](REAL-STUDENT-RECORD.md).

## Inventory

| user | account | real? | MSSV | class | format | myBK updated | imported | credits | GPA (4 / 10) | parser checks | app `student_courses` |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 457df6a6 | gmail | yes | 2313579 | MT23KHM4 | text | 2026-11-14 | 2026-11-20 | 111/128 | 3.1/4.0 / 7.56/10 | all ok | 97 (completed=42, not-started=55) |
| f33446aa | gmail | yes | 2313425 | MT23KHM5 | pdf | 2026-09-18 | 2026-11-21 | 116/128 | 3.5/4.0 / 8.38/10 | all ok | 98 (completed=45, in-progress=5, not-started=48) |
| 0cac4d05 | gmail | yes | 2353037 | CC23KHM6 | text | 2026-10-10 | 2026-11-24 | 106/128 | 3.6/4.0 / 8.43/10 | all ok | 107 (completed=42, in-progress=2, not-started=63) |
| c36762bb | gmail | yes | 2313221 | MT23KHM6 | pdf | 2026-11-21 | 2026-11-25 | 118/128 | 3.0/4.0 / 7.48/10 | all ok | 100 (completed=45, in-progress=1, not-started=54) |
| ebf4ff97 | bkuni.local (seeded) | no (demo) | 2310999 | MT23KHM9 | pdf | 2026-11-20 | 2026-11-28 | 106/128 | 3.41/4.0 / 8.03/10 | none | 46 (completed=42, in-progress=4) |
| d7f8277f | bkuni.local (seeded) | no (demo) | 2310998 | MT23KHM9 | pdf | 2026-11-20 | 2026-11-28 | 69/128 | 2.23/4.0 / 6.18/10 | none | 33 (completed=26, failed=1, in-progress=6) |

"real?" is a judgement, not a database field: `bkuni.local` accounts with MSSV 2310999/2310998, class MT23KHM9 and no parser checks look like seeded demo data; the gmail accounts carry plausible MSSVs, distinct class codes and passing parser checks.

Accounts with `student_courses` rows but no myBK import (entered by hand in the app, not extracted): 2ab3364f (28 rows).

## Record 1 — MSSV 2313579 (user 457df6a6)

- Name: NGUYỄN KHÁNH TRINH
- Class: MT23KHM4 · Faculty: Khoa Khoa học và Kỹ thuật Máy tính · Specialization: Khoa học Máy tính
- Program: DH_CQ_MT_KHM_2023 (applied from 2023, cohort 2023)
- Exported semester: 261 · myBK updated: 2026-11-14 · format: text · import status: OK
- Credits earned / required: **111 / 128** · GPA: **3.1/4.0** (7.56/10)
- lists_only_passed: False · passed_inferred: True

- Check `total_earned`: ok — Cộng tín chỉ đạt của các khối: 111; file ghi tích lũy: 111
- Check `block_earned`: ok — Mọi khối: tín chỉ các môn ≥ tín chỉ đạt của khối

**Graduation conditions**

| code | name | passed | score | letter | note |
|---|---|---|---|---|---|
| ENG_GC_600 | Đ/kiện tiếng Anh tốt nghiệp ĐH tiêu chuẩn, VLVH | no |  |  |  |
| SA4001 | Hoạt động sinh viên | no |  |  |  |

### BB · Các môn toán và Khoa học tự nhiên khác — 7/7 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| CO1007 | Cấu trúc Rời rạc cho Khoa học Máy tính | 4 | 5.9 | C | yes |  |  |
| CO2011 | Mô hình hóa Toán học | 3 | 7.5 | B | yes |  |  |

### BB · Toán — 15/15 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| MT1003 | Giải tích 1 | 4 | 6.9 | C+ | yes |  |  |
| MT1005 | Giải tích 2 | 4 | 5.8 | C | yes |  |  |
| MT1007 | Đại số Tuyến tính | 3 | 7.6 | B | yes |  |  |
| MT2013 | Xác suất và Thống kê | 4 | 8.5 | A | yes |  |  |

### BB · Khoa học Tự nhiên — 8/8 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| CH1003 | Hóa đại cương | 3 | 6.3 | C | yes |  |  |
| PH1003 | Vật lý 1 | 4 | 6.5 | C+ | yes |  |  |
| PH1007 | Thí nghiệm Vật lý | 1 | 6.5 | C+ | yes |  |  |

### BB · Kinh tế - Chính trị - Xã hội - Luật — 11/13 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| SP1007 | Pháp luật Việt Nam Đại cương | 2 | 8.2 | B+ | yes |  |  |
| SP1031 | Triết học Mác - Lênin | 3 | 7.8 | B | yes |  |  |
| SP1033 | Kinh tế Chính trị Mác - Lênin | 2 | 7.4 | B | yes |  |  |
| SP1035 | Chủ nghĩa Xã hội Khoa học | 2 | 8 | B+ | yes |  |  |
| SP1039 | Lịch sử Đảng Cộng sản Việt Nam | 2 | 7.5 | B | yes |  |  |

_1 other listed option(s) with no result._

### BB · Ngoại ngữ — 8/8 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| LA1003 | Anh văn 1 | 2 | 12 |  | yes |  |  |
| LA1005 | Anh văn 2 | 2 | 12 |  | yes |  |  |
| LA1007 | Anh văn 3 | 2 | 7.9 | B | yes |  |  |
| LA1009 | Anh văn 4 | 2 | 8.2 | B+ | yes |  |  |

### BB · Nhập môn — 3/3 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| CO1005 | Nhập môn Điện toán | 3 | 7.1 | B | yes |  |  |

### TC · Quản lý — 3/3 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| IM1025 | Quản lý Dự án cho Kỹ sư | 3 | 7.8 | B | yes |  |  |

_4 other listed option(s) with no result._

### BB · Con người và môi trường — 3/3 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| CO2001 | Kỹ năng Chuyên nghiệp cho Kỹ sư | 3 | 9.5 | A+ | yes |  |  |

### BB · Cơ sở ngành — 24/24 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| CO1023 | Hệ thống số | 3 | 5.5 | C | yes |  |  |
| CO1027 | Kỹ thuật Lập trình | 3 | 8.1 | B+ | yes |  |  |
| CO2003 | Cấu trúc Dữ liệu và Giải Thuật | 4 | 6.7 | C+ | yes |  |  |
| CO2007 | Kiến trúc Máy tính | 4 | 6.6 | C+ | yes |  |  |
| CO2013 | Hệ cơ sở Dữ liệu | 4 | 7.6 | B | yes |  |  |
| CO2017 | Hệ điều hành | 3 | 7.2 | B | yes |  |  |
| CO2039 | Lập trình Nâng cao | 3 | 7.7 | B | yes |  |  |

### BB · Chuyên ngành — 10/10 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| CO3001 | Công nghệ Phần mềm | 3 | 8.5 | A | yes |  |  |
| CO3005 | Nguyên lý Ngôn ngữ Lập trình | 4 | 5.6 | C | yes |  |  |
| CO3093 | Mạng máy tính | 3 | 8.1 | B+ | yes |  |  |

### TC · Chuyên ngành — 12/15 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| CO3043 | Phát triển Ứng dụng trên Thiết bị Di động | 3 | 8.8 | A | yes |  |  |
| CO3045 | Lập trình Game | 3 | 9.3 | A | yes |  |  |
| CO3061 | Nhập môn Trí tuệ Nhân tạo | 3 | 9.4 | A | yes |  |  |
| CO3117 | Học máy | 3 | 7.2 | B | yes |  |  |

_40 other listed option(s) with no result._

### TC · Chuyên ngành — 1/1 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| CO3101 | Đồ án Tổng hợp - Hướng Trí tuệ Nhân tạo | 1 | 9.5 | A+ | yes |  |  |

_4 other listed option(s) with no result._

### TC · Chuyên ngành — 1/1 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| CO3107 | Thực tập Đồ án môn học Đa ngành - Hướng Trí tuệ Nhân tạo | 1 | 9.5 | A+ | yes |  |  |

_2 other listed option(s) with no result._

### BB · Chứng chỉ Giáo dục Thể chất — 0/0 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| CCGDTC | Chứng chỉ Giáo Dục Thể Chất | 0 | 21 |  | yes |  |  |

### BB · Chứng chỉ Giáo dục Quốc phòng — 0/0 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| MI1003 | Giáo dục Quốc phòng | 0 | 21 |  | yes |  |  |

### TC · Tự chọn bổ sung / tự do — 3/9 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| IM3047 | Giao tiếp trong Kinh doanh | 3 | 9.3 | A | yes |  |  |

### BB · Tốt nghiệp — 2/8 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| CO3335 | Thực tập Ngoài trường | 2 | 10 | A+ | yes |  |  |

_2 other listed option(s) with no result._

## Record 2 — MSSV 2313425 (user f33446aa)

- Name: HUỲNH MINH TIẾN
- Class: MT23KHM5 · Faculty: Khoa Khoa học và Kỹ thuật Máy tính · Specialization: Khoa học Máy tính
- Program: DH_CQ_MT_KHM_2023 (applied from 2023, cohort 2023)
- Exported semester: 261 · myBK updated: 2026-09-18 · format: pdf · import status: OK
- Credits earned / required: **116 / 128** · GPA: **3.5/4.0** (8.38/10)
- lists_only_passed: False · passed_inferred: None

- Check `total_earned`: ok — Cộng tín chỉ đạt của các khối: 116; file ghi tích lũy: 116
- Check `block_earned`: ok — Mọi khối: tín chỉ các môn ≥ tín chỉ đạt của khối

**Graduation conditions**

| code | name | passed | score | letter | note |
|---|---|---|---|---|---|
| ENG_GC_600 | Đ/kiện tiếng Anh tốt nghiệp ĐH tiêu chuẩn, VLVH | no |  |  |  |
| SA4001 | Hoạt động sinh viên | yes | 21 |  |  |

### BB · Các môn toán và Khoa học tự nhiên khác — 7/7 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| CO1007 | Cấu trúc Rời rạc cho Khoa học Máy tính | 4 | 6.5 | C+ | yes |  |  |
| CO2011 | Mô hình hóa Toán học | 3 | 7.7 | B | yes |  |  |

### BB · Toán — 15/15 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| MT1003 | Giải tích 1 | 4 | 8.4 | B+ | yes |  |  |
| MT1005 | Giải tích 2 | 4 | 8.7 | A | yes |  |  |
| MT1007 | Đại số Tuyến tính | 3 | 9.5 | A+ | yes |  |  |
| MT2013 | Xác suất và Thống kê | 4 | 9.4 | A | yes |  |  |

### BB · Khoa học Tự nhiên — 8/8 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| CH1003 | Hóa đại cương | 3 | 9.8 | A+ | yes |  |  |
| PH1003 | Vật lý 1 | 4 | 7.6 | B | yes |  |  |
| PH1007 | Thí nghiệm Vật lý | 1 | 6.8 | C+ | yes |  |  |

### BB · Kinh tế - Chính trị - Xã hội - Luật — 13/13 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| SP1007 | Pháp luật Việt Nam Đại cương | 2 | 7.5 | B | yes |  |  |
| SP1031 | Triết học Mác - Lênin | 3 | 8.3 | B+ | yes |  |  |
| SP1033 | Kinh tế Chính trị Mác - Lênin | 2 | 7 | B | yes |  |  |
| SP1035 | Chủ nghĩa Xã hội Khoa học | 2 | 8.1 | B+ | yes |  |  |
| SP1037 | Tư tưởng Hồ Chí Minh | 2 | 7.9 | B | yes |  |  |
| SP1039 | Lịch sử Đảng Cộng sản Việt Nam | 2 | 8.5 | A | yes |  |  |

### BB · Ngoại ngữ — 8/8 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| LA1003 | Anh văn 1 | 2 | 12 |  | yes |  |  |
| LA1005 | Anh văn 2 | 2 | 12 |  | yes |  |  |
| LA1007 | Anh văn 3 | 2 | 6.7 | C+ | yes |  |  |
| LA1009 | Anh văn 4 | 2 | 12 |  | yes |  |  |

### BB · Nhập môn — 3/3 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| CO1005 | Nhập môn Điện toán | 3 | 8.3 | B+ | yes |  |  |

### TC · Quản lý — 3/3 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| IM1025 | Quản lý Dự án cho Kỹ sư | 3 | 8.9 | A | yes |  |  |

_4 other listed option(s) with no result._

### BB · Con người và môi trường — 3/3 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| CO2001 | Kỹ năng Chuyên nghiệp cho Kỹ sư | 3 | 9 | A | yes |  |  |

### BB · Cơ sở ngành — 24/24 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| CO1023 | Hệ thống số | 3 | 6.9 | C+ | yes |  |  |
| CO1027 | Kỹ thuật Lập trình | 3 | 9 | A | yes |  |  |
| CO2003 | Cấu trúc Dữ liệu và Giải Thuật | 4 | 6.9 | C+ | yes |  |  |
| CO2007 | Kiến trúc Máy tính | 4 | 7.6 | B | yes |  |  |
| CO2013 | Hệ cơ sở Dữ liệu | 4 | 7.7 | B | yes |  |  |
| CO2017 | Hệ điều hành | 3 | 7.4 | B | yes |  |  |
| CO2039 | Lập trình Nâng cao | 3 | 9.3 | A | yes |  |  |

### BB · Chuyên ngành — 10/10 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| CO3001 | Công nghệ Phần mềm | 3 | 8.9 | A | yes |  |  |
| CO3005 | Nguyên lý Ngôn ngữ Lập trình | 4 | 8.5 | A | yes |  |  |
| CO3093 | Mạng máy tính | 3 | 8.4 | B+ | yes |  |  |

### TC · Chuyên ngành — 15/15 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| CO3011 | Quản lý Dự án Phần mềm | 3 | 8.9 | A | yes |  |  |
| CO3027 | Thương mại Điện tử | 3 | 8.5 | A | yes |  |  |
| CO3043 | Phát triển Ứng dụng trên Thiết bị Di động | 3 | 8.8 | A | yes |  |  |
| CO3049 | Lập trình Web | 3 | 9.6 | A+ | yes |  |  |
| CO3065 | Công nghệ Phần mềm Nâng cao | 3 | 9.4 | A | yes |  |  |

_39 other listed option(s) with no result._

### TC · Chuyên ngành — 1/1 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| CO3103 | Đồ án Tổng hợp - hướng Công nghệ Phần mềm | 1 | 10 | A+ | yes |  |  |

_4 other listed option(s) with no result._

### TC · Chuyên ngành — 1/1 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| CO3109 | Thực tập Đồ án môn học Đa ngành - Hướng công Nghệ phần mềm | 1 | 10 | A+ | yes |  |  |

_2 other listed option(s) with no result._

### BB · Chứng chỉ Giáo dục Thể chất — 0/0 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| CCGDTC | Chứng chỉ Giáo Dục Thể Chất | 0 | 21 |  | yes |  |  |

### BB · Chứng chỉ Giáo dục Quốc phòng — 0/0 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| MI1003 | Giáo dục Quốc phòng | 0 | 21 |  | yes |  |  |

### TC · Tự chọn bổ sung / tự do — 3/9 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| CH4079 | Hóa học xanh | 3 | 9.4 | A | yes |  |  |

### BB · Tốt nghiệp — 2/8 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| CO3335 | Thực tập Ngoài trường | 2 | 10 | A+ | yes |  |  |

_2 other listed option(s) with no result._

## Record 3 — MSSV 2353037 (user 0cac4d05)

- Name: LÊ ĐẶNG KHÁNH QUỲNH
- Class: CC23KHM6 · Faculty: Khoa Khoa học và Kỹ thuật Máy tính · Specialization: Khoa học Máy tính
- Program: DH_CQ_MT_KHM_2023 (applied from 2023, cohort 2023)
- Exported semester: 261 · myBK updated: 2026-10-10 · format: text · import status: OK
- Credits earned / required: **106 / 128** · GPA: **3.6/4.0** (8.43/10)
- lists_only_passed: False · passed_inferred: True

- Check `total_earned`: ok — Cộng tín chỉ đạt của các khối: 106; file ghi tích lũy: 106
- Check `block_earned`: ok — Mọi khối: tín chỉ các môn ≥ tín chỉ đạt của khối

**Graduation conditions**

| code | name | passed | score | letter | note |
|---|---|---|---|---|---|
| ENG_GE_2 | Đ/kiện tiếng Anh tốt nghiệp ĐH CTTA/CTTT, tiêu chuẩn, CTTN, PFIEV, VLVH | yes | 21 |  |  |
| SA4001 | Hoạt động sinh viên | yes | 21 |  |  |

### BB · Các môn toán và Khoa học tự nhiên khác — 7/7 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| CO1007 | Cấu trúc Rời rạc cho Khoa học Máy tính | 4 | 6.8 | C+ | yes |  |  |
| CO2011 | Mô hình hóa Toán học | 3 | 8.1 | B+ | yes |  |  |

### BB · Toán — 15/15 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| MT1003 | Giải tích 1 | 4 | 7.8 | B | yes |  |  |
| MT1005 | Giải tích 2 | 4 | 9.2 | A | yes |  |  |
| MT1007 | Đại số Tuyến tính | 3 | 7.1 | B | yes |  |  |
| MT2013 | Xác suất và Thống kê | 4 | 8.4 | B+ | yes |  |  |

### BB · Khoa học Tự nhiên — 8/8 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| CH1003 | Hóa đại cương | 3 | 9.7 | A+ | yes |  |  |
| PH1003 | Vật lý 1 | 4 | 8.8 | A | yes |  |  |
| PH1007 | Thí nghiệm Vật lý | 1 | 9.8 | A+ | yes |  |  |

### BB · Kinh tế - Chính trị - Xã hội - Luật — 11/13 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| SP1007 | Pháp luật Việt Nam Đại cương | 2 | 8.5 | A | yes |  |  |
| SP1031 | Triết học Mác - Lênin | 3 | 8.9 | A | yes |  |  |
| SP1033 | Kinh tế Chính trị Mác - Lênin | 2 | 8.2 | B+ | yes |  |  |
| SP1035 | Chủ nghĩa Xã hội Khoa học | 2 | 7.8 | B | yes |  |  |
| SP1039 | Lịch sử Đảng Cộng sản Việt Nam | 2 | 7.5 | B | yes |  |  |
| SP1041 | Kỹ năng mềm | 0 | 7.8 | B | yes |  |  |

_1 other listed option(s) with no result._

### TC · Kinh tế - Chính trị - Xã hội - Luật — 0/0 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| SP1019 | Kỹ năng Xã hội D (Nhiếp Ảnh) | 0 | 7.2 | B | yes |  |  |

_8 other listed option(s) with no result._

### BB · Ngoại ngữ — 8/8 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| LA1003 | Anh văn 1 | 2 | 12 |  | yes |  |  |
| LA1005 | Anh văn 2 | 2 | 12 |  | yes |  |  |
| LA1007 | Anh văn 3 | 2 | 12 |  | yes |  |  |
| LA1009 | Anh văn 4 | 2 | 12 |  | yes |  |  |

### BB · Nhập môn — 3/3 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| CO1005 | Nhập môn Điện toán | 3 | 8.7 | A | yes |  |  |

### TC · Quản lý — 0/3 credits

_No course with a result in this block._

_5 other listed option(s) with no result._

### BB · Con người và môi trường — 3/3 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| CO2001 | Kỹ năng Chuyên nghiệp cho Kỹ sư | 3 | 9.5 | A+ | yes |  |  |

### BB · Cơ sở ngành — 24/24 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| CO1023 | Hệ thống số | 3 | 8.8 | A | yes |  |  |
| CO1027 | Kỹ thuật Lập trình | 3 | 8 | B+ | yes |  |  |
| CO2003 | Cấu trúc Dữ liệu và Giải Thuật | 4 | 6.9 | C+ | yes |  |  |
| CO2007 | Kiến trúc Máy tính | 4 | 7.3 | B | yes |  |  |
| CO2013 | Hệ cơ sở Dữ liệu | 4 | 8.3 | B+ | yes |  |  |
| CO2017 | Hệ điều hành | 3 | 6.7 | C+ | yes |  |  |
| CO2039 | Lập trình Nâng cao | 3 | 9.7 | A+ | yes |  |  |

### BB · Chuyên ngành — 10/10 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| CO3001 | Công nghệ Phần mềm | 3 | 8.6 | A | yes |  |  |
| CO3005 | Nguyên lý Ngôn ngữ Lập trình | 4 | 8.8 | A | yes |  |  |
| CO3093 | Mạng máy tính | 3 | 8.8 | A | yes |  |  |

### TC · Chuyên ngành — 9/15 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| CO3061 | Nhập môn Trí tuệ Nhân tạo | 3 | 9.4 | A | yes |  |  |
| CO3085 | Xử lý Ngôn ngữ Tự nhiên | 3 | 9.6 | A+ | yes |  |  |
| CO3117 | Học máy | 3 | 9 | A | yes |  |  |

_41 other listed option(s) with no result._

### TC · Chuyên ngành — 1/1 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| CO3101 | Đồ án Tổng hợp - Hướng Trí tuệ Nhân tạo | 1 | 8.5 | A | yes |  |  |

_4 other listed option(s) with no result._

### TC · Chuyên ngành — 1/1 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| CO3107 | Thực tập Đồ án môn học Đa ngành - Hướng Trí tuệ Nhân tạo | 1 | 10 | A+ | yes |  |  |

_2 other listed option(s) with no result._

### BB · Chứng chỉ Giáo dục Thể chất — 0/0 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| CCGDTC | Chứng chỉ Giáo Dục Thể Chất | 0 | 21 |  | yes |  |  |

### BB · Chứng chỉ Giáo dục Quốc phòng — 0/0 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| MI1003 | Giáo dục Quốc phòng | 0 | 21 |  | yes |  |  |

### TC · Tự chọn bổ sung / tự do — 4/9 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| GE1013 | Khoa học Trái đất | 4 | 9.1 | A | yes |  |  |

### BB · Tốt nghiệp — 2/8 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| CO3335 | Thực tập Ngoài trường | 2 | 8.3 | B+ | yes |  |  |

_2 other listed option(s) with no result._

## Record 4 — MSSV 2313221 (user c36762bb)

- Name: PHAN LÊ THIÊN
- Class: MT23KHM6 · Faculty: Khoa Khoa học và Kỹ thuật Máy tính · Specialization: Khoa học Máy tính
- Program: DH_CQ_MT_KHM_2023 (applied from 2023, cohort 2023)
- Exported semester: 261 · myBK updated: 2026-11-21 · format: pdf · import status: OK
- Credits earned / required: **118 / 128** · GPA: **3.0/4.0** (7.48/10)
- lists_only_passed: False · passed_inferred: None

- Check `total_earned`: ok — Cộng tín chỉ đạt của các khối: 118; file ghi tích lũy: 118
- Check `block_earned`: ok — Mọi khối: tín chỉ các môn ≥ tín chỉ đạt của khối

**Graduation conditions**

| code | name | passed | score | letter | note |
|---|---|---|---|---|---|
| ENG_GC_600 | Đ/kiện tiếng Anh tốt nghiệp ĐH tiêu chuẩn, VLVH | no |  |  |  |
| SA4001 | Hoạt động sinh viên | yes | 21 |  |  |

### BB · Các môn toán và Khoa học tự nhiên khác — 7/7 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| CO1007 | Cấu trúc Rời rạc cho Khoa học Máy tính | 4 | 7.1 | B | yes |  |  |
| CO2011 | Mô hình hóa Toán học | 3 | 6.6 | C+ | yes |  |  |

### BB · Toán — 15/15 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| MT1003 | Giải tích 1 | 4 | 7.3 | B | yes |  |  |
| MT1005 | Giải tích 2 | 4 | 9.1 | A | yes |  |  |
| MT1007 | Đại số Tuyến tính | 3 | 7.9 | B | yes |  |  |
| MT2013 | Xác suất và Thống kê | 4 | 7.8 | B | yes |  |  |

### BB · Khoa học Tự nhiên — 8/8 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| CH1003 | Hóa đại cương | 3 | 8 | B+ | yes |  |  |
| PH1003 | Vật lý 1 | 4 | 6.5 | C+ | yes |  |  |
| PH1007 | Thí nghiệm Vật lý | 1 | 6.8 | C+ | yes |  |  |

### BB · Kinh tế - Chính trị - Xã hội - Luật — 13/13 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| SP1007 | Pháp luật Việt Nam Đại cương | 2 | 9.5 | A+ | yes |  |  |
| SP1031 | Triết học Mác - Lênin | 3 | 8.1 | B+ | yes |  |  |
| SP1033 | Kinh tế Chính trị Mác - Lênin | 2 | 7.4 | B | yes |  |  |
| SP1035 | Chủ nghĩa Xã hội Khoa học | 2 | 7.5 | B | yes |  |  |
| SP1037 | Tư tưởng Hồ Chí Minh | 2 | 6.7 | C+ | yes |  |  |
| SP1039 | Lịch sử Đảng Cộng sản Việt Nam | 2 | 7 | B | yes |  |  |

### BB · Ngoại ngữ — 8/8 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| LA1003 | Anh văn 1 | 2 | 12 |  | yes |  |  |
| LA1005 | Anh văn 2 | 2 | 12 |  | yes |  |  |
| LA1007 | Anh văn 3 | 2 | 12 |  | yes |  |  |
| LA1009 | Anh văn 4 | 2 | 12 |  | yes |  |  |

### BB · Nhập môn — 3/3 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| CO1005 | Nhập môn Điện toán | 3 | 9.1 | A | yes |  |  |

### TC · Quản lý — 3/3 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| IM1013 | Kinh tế học Đại cương | 3 | 7.8 | B | yes |  |  |

_4 other listed option(s) with no result._

### BB · Con người và môi trường — 3/3 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| CO2001 | Kỹ năng Chuyên nghiệp cho Kỹ sư | 3 | 8.1 | B+ | yes |  |  |

### BB · Cơ sở ngành — 24/24 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| CO1023 | Hệ thống số | 3 | 6.8 | C+ | yes |  |  |
| CO1027 | Kỹ thuật Lập trình | 3 | 7.2 | B | yes |  |  |
| CO2003 | Cấu trúc Dữ liệu và Giải Thuật | 4 | 5.3 | D+ | yes |  |  |
| CO2007 | Kiến trúc Máy tính | 4 | 5.3 | D+ | yes |  |  |
| CO2013 | Hệ cơ sở Dữ liệu | 4 | 7.4 | B | yes |  |  |
| CO2017 | Hệ điều hành | 3 | 6.4 | C | yes |  |  |
| CO2039 | Lập trình Nâng cao | 3 | 8 | B+ | yes |  |  |

### BB · Chuyên ngành — 10/10 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| CO3001 | Công nghệ Phần mềm | 3 | 8.8 | A | yes |  |  |
| CO3005 | Nguyên lý Ngôn ngữ Lập trình | 4 | 4.5 | D | yes |  |  |
| CO3093 | Mạng máy tính | 3 | 7.7 | B | yes |  |  |

### TC · Chuyên ngành — 12/15 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| CO3043 | Phát triển Ứng dụng trên Thiết bị Di động | 3 | 9.1 | A | yes |  |  |
| CO3045 | Lập trình Game | 3 | 8.5 | A | yes |  |  |
| CO3061 | Nhập môn Trí tuệ Nhân tạo | 3 | 7.6 | B | yes |  |  |
| CO3117 | Học máy | 3 | 7.4 | B | yes |  |  |

_40 other listed option(s) with no result._

### TC · Chuyên ngành — 0/1 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| CO3101 | Đồ án Tổng hợp - Hướng Trí tuệ Nhân tạo | 1 | 3 | F | no |  |  |

_4 other listed option(s) with no result._

### TC · Chuyên ngành — 1/1 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| CO3107 | Thực tập Đồ án môn học Đa ngành - Hướng Trí tuệ Nhân tạo | 1 | 9 | A | yes |  |  |

_2 other listed option(s) with no result._

### BB · Chứng chỉ Giáo dục Thể chất — 0/0 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| CCGDTC | Chứng chỉ Giáo Dục Thể Chất | 0 | 21 |  | yes |  |  |

### BB · Chứng chỉ Giáo dục Quốc phòng — 0/0 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| MI1003 | Giáo dục Quốc phòng | 0 | 21 |  | yes |  |  |

### TC · Tự chọn bổ sung / tự do — 9/9 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| CH4079 | Hóa học xanh | 3 | 9.2 | A | yes |  |  |
| IM1019 | Tiếp thị Căn bản | 3 | 7.9 | B | yes |  |  |
| IM1021 | Khởi nghiệp | 3 | 8.4 | B+ | yes |  |  |

### BB · Tốt nghiệp — 2/8 credits

| code | name | credits | score | letter | passed | free elective | note |
|---|---|---|---|---|---|---|---|
| CO3335 | Thực tập Ngoài trường | 2 | 9 | A | yes |  |  |

_2 other listed option(s) with no result._
