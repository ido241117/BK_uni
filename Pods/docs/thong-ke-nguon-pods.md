# Thống kê dữ liệu nguồn trong Pods

Số liệu đọc từ PostgreSQL local `pods_local` và danh mục đề cương JSON từ myBK; không truy vấn hồ sơ sinh viên.

- Bảng trong schema nguồn: `curriculum_catalog`, `curriculum_detail`, `group_subject`, `ownership_marker`, `subject_group`, `teaching_plan`.
- Danh mục CTĐT: 1481; chi tiết CTĐT: 1481; trong đó 325 bản có parent_source_id.
- Dòng khối: 16294; liên kết môn–khối: 73910; dòng kế hoạch học: 15694.
- Bản chi tiết không có khối: 35; không có môn trong khối: 41; không có dòng kế hoạch: 1123.
- 3045 mã môn phân biệt từ khối và kế hoạch; 1828 mã có ít nhất một bản trong danh mục đề cương; 1217 mã chưa thấy trong danh mục đã tải. Đây là độ phủ tên mã, không phải độ phủ quan hệ đúng/đủ.
- Danh mục đề cương: 6813 phiên bản; chưa tải và phân tích đầy đủ các bản.

## Chương trình có cha và dòng kế hoạch

| Phân loại | Số bản | Không có kế hoạch riêng |
| --- | ---: | ---: |
| Không có CTĐT cha | 1156 | 798 |
| Có CTĐT cha | 325 | 325 |

Không có dòng kế hoạch riêng không tự kết luận sai hay được phép kế thừa kế hoạch cha.

## Giá trị requiredType từ nguồn

| Giá trị | Số khối |
| --- | ---: |
| B | 11861 |
| C | 4433 |

Giữ mã nguồn và xác minh ý nghĩa trước khi áp quy tắc.

## Phân bố mã loại chương trình

| Program | Số bản |
| --- | ---: |
| CQ | 724 |
| CTTA | 183 |
| CLC | 138 |
| KSTN | 127 |
| CNTN | 87 |
| PFIEV | 77 |
| TT | 42 |
| (null) | 40 |
| DHNB | 23 |
| NN | 14 |
| NHAT | 13 |
| CTTT | 5 |
| CTQT | 3 |
| DTTX | 3 |
| SN | 2 |

Mọi bản trong tập catalog đã lọc trainingLevel=DH và trainingType=CQ; program là trường riêng, không mặc định tất cả thuộc chương trình tiêu chuẩn CQ.
