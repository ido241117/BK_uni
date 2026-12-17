# Rà soát cấu trúc chương trình BK_uni

Ảnh chụp trực tiếp schema `bk_uni`, giao dịch chỉ đọc. Không truy vấn bảng sinh viên.

## Chỉ số tổng hợp

- Tổng số chương trình: 132.
- Không có môn liên kết: 0.
- Không có khối trong course_groups: 0 (không tự kết luận lỗi).
- Không có quan hệ môn: 0 (có thể là thiếu dữ liệu hoặc thực sự không có).
- Đánh dấu bắt buộc chuyên ngành nhưng không có danh mục chuyên ngành: 0.
- Thiếu ít nhất một kỳ khuyến nghị: 132.
- Mã nguồn trùng sau khi bỏ khoảng trắng và không phân biệt hoa thường: 0.
- Khối cha không cùng chương trình hoặc không tồn tại: 0.
- Chuyên ngành của khối không cùng chương trình hoặc không tồn tại: 0.
- Thành viên khối không thuộc danh sách môn chương trình: 0.
- Quan hệ môn trỏ về chính nó: 0.

## Trường hợp cần kiểm chứng khi chuẩn hóa

- Khối con: 116 khối trong 31 chương trình.
- Môn xuất hiện trong nhiều khối gốc loại listed: 0 cặp môn–chương trình trong 0 chương trình.
- Tên khối trùng trong cùng chương trình (bỏ khoảng trắng, không phân biệt hoa thường): 0 nhóm tên trong 0 chương trình.
- Cùng cặp môn có nhiều loại quan hệ: 0 trường hợp.
- Đây là dấu hiệu cần xét ý nghĩa; không tự coi là dữ liệu sai.

## Loại khối

| Loại | Phạm vi | Số khối | Không có ngưỡng số môn và tín chỉ |
| --- | --- | ---: | ---: |
| elective | any | 130 | 0 |
| elective | listed | 407 | 0 |
| required | listed | 47 | 0 |

Các mục không có ngưỡng chưa mặc định là lỗi; cần đọc ý nghĩa của từng loại khối.

## Từng chương trình

| Mã nội bộ | Mã nguồn | Khóa | Môn | Khối | Quan hệ | Chuyên ngành | Môn có kỳ khuyến nghị |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| AE-2023-KTHK | DH_CQ_GT_HKG_2023 | 2023 | 66 | 3 | 62 | 0 | 44/66 |
| AE-2024-KTHK | DH_CQ_GT_NG_7520120_2024 | 2024 | 69 | 3 | 62 | 0 | 44/69 |
| AE-2026-KTHK | DH_CQ_GT_NG_7520120_2026 | 2026 | 74 | 5 | 56 | 0 | 44/74 |
| AR-2023-KT | DH_CQ_XD_KTR_2023 | 2023 | 54 | 4 | 27 | 1 | 38/54 |
| AR-2024-KT | DH_CQ_XD_NG_7580101_2024 | 2024 | 56 | 5 | 30 | 2 | 40/56 |
| AR-2026-KT | DH_CQ_XD_NG_7580101_2026 | 2026 | 68 | 10 | 29 | 2 | 39/68 |
| AUT-2023-KTOT | DH_CQ_GT_KTO_2023 | 2023 | 53 | 2 | 58 | 0 | 43/53 |
| AUT-2024-KTOT | DH_CQ_GT_NG_7520130_2024 | 2024 | 54 | 2 | 60 | 0 | 45/54 |
| AUT-2026-KTOT | DH_CQ_GT_NG_7520130_2026 | 2026 | 94 | 7 | 59 | 0 | 41/94 |
| BA-2025-QTKD | DH_CQ_QL_NG_7340101_2025 | 2025 | 66 | 9 | 31 | 2 | 38/66 |
| BA-2026-QTKD | DH_CQ_QL_NG_7340101_2026 | 2026 | 85 | 10 | 29 | 2 | 41/85 |
| BT-2023-CNSH | DH_CQ_HC_CSH_2023 | 2023 | 54 | 4 | 39 | 0 | 38/54 |
| BT-2024-CNSH | DH_CQ_HC_NG_7420201_2024 | 2024 | 59 | 3 | 52 | 0 | 45/59 |
| BT-2026-CNSH | DH_CQ_HC_NG_7420201_2026 | 2026 | 65 | 4 | 34 | 0 | 46/65 |
| CA-2023-DKTDH | DH_CQ_DD_DTH_2023 | 2023 | 62 | 3 | 69 | 0 | 42/62 |
| CA-2024-DKTDH | DH_CQ_DD_NG_7520216_2024 | 2024 | 62 | 4 | 75 | 0 | 43/62 |
| CA-2026-DKTDH | DH_CQ_DD_NG_7520216_2026 | 2026 | 69 | 5 | 64 | 0 | 43/69 |
| CE-2023-KTMT | DH_CQ_MT_KTM_2023 | 2023 | 66 | 6 | 47 | 2 | 41/66 |
| CE-2024-KTMT | DH_CQ_MT_NG_7480106_2024 | 2024 | 65 | 7 | 45 | 3 | 39/65 |
| CE-2026-KTMT | DH_CQ_MT_NG_7480106_2026 | 2026 | 73 | 7 | 36 | 3 | 39/73 |
| CEM-2024-KTEXD | DH_CQ_XD_NG_7580301_2024 | 2024 | 55 | 3 | 19 | 0 | 43/55 |
| CEM-2026-KTEXD | DH_CQ_XD_NG_7580301_2026 | 2026 | 63 | 4 | 18 | 0 | 44/63 |
| CHE-2023-KTHH | DH_CQ_HC_HC1_2023 | 2023 | 76 | 4 | 63 | 0 | 38/76 |
| CHE-2024-KTHH | DH_CQ_HC_NG_7520301_2024 | 2024 | 88 | 6 | 88 | 3 | 43/88 |
| CHE-2026-KTHH | DH_CQ_HC_NG_7520301_2026 | 2026 | 96 | 7 | 74 | 3 | 44/96 |
| CM-2023-CNVLXD | DH_CQ_XD_CVX_2023 | 2023 | 49 | 2 | 34 | 0 | 45/49 |
| CM-2024-CNVLXD | DH_CQ_XD_NG_7510105_2024 | 2024 | 51 | 3 | 34 | 0 | 44/51 |
| CM-2026-CNVLXD | DH_CQ_XD_NG_7510105_2026 | 2026 | 60 | 3 | 30 | 0 | 46/60 |
| COE-2023-XDCTB | DH_CQ_XD_KXB_2023 | 2023 | 49 | 2 | 30 | 0 | 45/49 |
| COE-2024-XDCTB | DH_CQ_XD_NG_7580203_2024 | 2024 | 51 | 2 | 30 | 0 | 45/51 |
| COE-2026-XDCTB | DH_CQ_XD_NG_7580203_2026 | 2026 | 63 | 4 | 30 | 0 | 45/63 |
| CS-2023-KHMT | DH_CQ_MT_KHM_2023 | 2023 | 96 | 10 | 37 | 5 | 37/96 |
| CS-2024-KHMT | DH_CQ_MT_NG_7480101_2024 | 2024 | 90 | 9 | 36 | 4 | 37/90 |
| CS-2026-KHMT | DH_CQ_MT_NG_7480101_2026 | 2026 | 98 | 9 | 33 | 4 | 37/98 |
| CVE-2023-KTXD | DH_CQ_XD_KTX_2023 | 2023 | 52 | 3 | 36 | 0 | 44/52 |
| CVE-2024-KTXD | DH_CQ_XD_NG_7580201_2024 | 2024 | 54 | 3 | 36 | 0 | 44/54 |
| CVE-2026-KTXD | DH_CQ_XD_NG_7580201_2026 | 2026 | 65 | 4 | 37 | 0 | 45/65 |
| DM-2023-2DK | DH_CQ_DD_2DK_2023 | 2023 | 91 | 4 | 117 | 0 | 2/91 |
| DM-2023-2DT | DH_CQ_DD_2DT_2023 | 2023 | 86 | 4 | 89 | 0 | 2/86 |
| DM-2023-2KD | DH_CQ_DD_2KD_2023 | 2023 | 91 | 4 | 117 | 0 | 2/91 |
| DM-2023-2KT | DH_CQ_DD_2KT_2023 | 2023 | 83 | 4 | 95 | 0 | 2/83 |
| DM-2023-2TD | DH_CQ_DD_2TD_2023 | 2023 | 86 | 4 | 89 | 0 | 2/86 |
| DM-2023-2TK | DH_CQ_DD_2TK_2023 | 2023 | 83 | 4 | 95 | 0 | 2/83 |
| DM-2023-THK | DH_CQ_GT_THK_2023 | 2023 | 79 | 4 | 61 | 0 | 45/79 |
| DM-2024-THK | DH_CQ_GT_NG_THK_2024 | 2024 | 88 | 5 | 62 | 0 | 51/88 |
| DS-2024-KHDL | DH_CQ_UD_NG_7460108_2024 | 2024 | 61 | 4 | 27 | 0 | 42/61 |
| DS-2026-KHDL | DH_CQ_UD_NG_7460108_2026 | 2026 | 68 | 5 | 24 | 0 | 42/68 |
| EE-2023-KTDIEN | DH_CQ_DD_KDI_2023 | 2023 | 69 | 3 | 100 | 0 | 40/69 |
| EE-2024-KTDIEN | DH_CQ_DD_NG_7520201_2024 | 2024 | 70 | 4 | 102 | 0 | 43/70 |
| EE-2026-KTDIEN | DH_CQ_DD_NG_7520201_2026 | 2026 | 77 | 4 | 89 | 0 | 44/77 |
| EM-2023-CKT | DH_CQ_UD_CKT_2023 | 2023 | 70 | 3 | 64 | 0 | 42/70 |
| EM-2024-CKT | DH_CQ_UD_NG_7520101_2024 | 2024 | 65 | 3 | 59 | 0 | 45/65 |
| EM-2026-CKT | DH_CQ_UD_NG_7520101_2026 | 2026 | 66 | 4 | 43 | 0 | 44/66 |
| ENV-2023-KTMTR | DH_CQ_MO_KMT_2023 | 2023 | 63 | 4 | 29 | 0 | 33/63 |
| ENV-2024-KTMTR | DH_CQ_MO_NG_7520320_2024 | 2024 | 69 | 4 | 41 | 0 | 40/69 |
| ENV-2026-KTMTR | DH_CQ_MO_NG_7520320_2026 | 2026 | 77 | 5 | 31 | 0 | 40/77 |
| EP-2023-VLKT | DH_CQ_UD_VLY_2023 | 2023 | 84 | 9 | 33 | 1 | 37/84 |
| EP-2024-VLKT | DH_CQ_UD_NG_7520401_2024 | 2024 | 65 | 10 | 33 | 3 | 37/65 |
| EP-2026-VLKT | DH_CQ_UD_NG_7520401_2026 | 2026 | 75 | 10 | 27 | 3 | 38/75 |
| ET-2023-DTVT | DH_CQ_DD_DVT_2023 | 2023 | 67 | 3 | 93 | 0 | 42/67 |
| ET-2024-DTVT | DH_CQ_DD_NG_7520207_2024 | 2024 | 67 | 4 | 94 | 0 | 43/67 |
| ET-2026-DTVT | DH_CQ_DD_NG_7520207_2026 | 2026 | 74 | 5 | 80 | 0 | 43/74 |
| FT-2023-CNTP | DH_CQ_HC_HTP_2023 | 2023 | 59 | 4 | 41 | 0 | 41/59 |
| FT-2024-CNTP | DH_CQ_HC_NG_7540101_2024 | 2024 | 58 | 4 | 40 | 0 | 46/58 |
| FT-2026-CNTP | DH_CQ_HC_NG_7540101_2026 | 2026 | 66 | 5 | 29 | 0 | 47/66 |
| GE-2023-KTDC | DH_CQ_DC_DC1_2023 | 2023 | 69 | 12 | 30 | 3 | 29/69 |
| GE-2024-KTDC | DH_CQ_DC_NG_7520501_2024 | 2024 | 64 | 3 | 29 | 0 | 43/64 |
| GE-2026-KTDC | DH_CQ_DC_NG_7520501_2026 | 2026 | 68 | 5 | 25 | 0 | 46/68 |
| GEO-2023-TDBD | DH_CQ_XD_TDI_2023 | 2023 | 48 | 2 | 25 | 0 | 44/48 |
| GEO-2024-TDBD | DH_CQ_XD_NG_7520503_2024 | 2024 | 50 | 2 | 25 | 0 | 44/50 |
| GEO-2026-TDBD | DH_CQ_XD_NG_7520503_2026 | 2026 | 59 | 3 | 24 | 0 | 45/59 |
| GTE-2024-DKTXD | DH_CQ_DC_NG_7580211_2024 | 2024 | 55 | 3 | 24 | 0 | 47/55 |
| GTE-2026-DKTXD | DH_CQ_DC_NG_7580211_2026 | 2026 | 62 | 5 | 20 | 0 | 45/62 |
| HE-2024-KTN | DH_CQ_CK_NG_7520115_2024 | 2024 | 62 | 7 | 50 | 2 | 42/62 |
| HE-2026-KTN | DH_CQ_CK_NG_7520115_2026 | 2026 | 75 | 5 | 35 | 0 | 47/75 |
| HWE-2023-XDCTT | DH_CQ_XD_KXT_2023 | 2023 | 49 | 2 | 30 | 0 | 45/49 |
| HWE-2024-XDCTT | DH_CQ_XD_NG_7580202_2024 | 2024 | 51 | 2 | 30 | 0 | 45/51 |
| HWE-2026-XDCTT | DH_CQ_XD_NG_7580202_2026 | 2026 | 60 | 3 | 29 | 0 | 46/60 |
| ICD-2023-TKVM | DH_CQ_DD_NG_VIM_2023 | 2023 | 61 | 4 | 73 | 0 | 44/61 |
| ICD-2024-TKVM | DH_CQ_DD_NG_7520202_2024 | 2024 | 61 | 4 | 73 | 0 | 43/61 |
| ICD-2026-TKVM | DH_CQ_DD_NG_7520202_2026 | 2026 | 68 | 4 | 63 | 0 | 44/68 |
| IE-2023-KTCSHT | DH_CQ_XD_COS_2023 | 2023 | 49 | 2 | 30 | 0 | 45/49 |
| IE-2024-KTCSHT | DH_CQ_XD_NG_7580210_2024 | 2024 | 51 | 2 | 30 | 0 | 45/51 |
| IE-2026-KTCSHT | DH_CQ_XD_NG_7580210_2026 | 2026 | 62 | 4 | 30 | 0 | 45/62 |
| IM-2023-QLCN | DH_CQ_QL_QCN_2023 | 2023 | 77 | 8 | 44 | 2 | 39/77 |
| IM-2024-QLCN | DH_CQ_QL_NG_7510601_2024 | 2024 | 77 | 8 | 42 | 3 | 40/77 |
| IM-2026-QLCN | DH_CQ_QL_NG_7510601_2026 | 2026 | 92 | 7 | 39 | 1 | 41/92 |
| IMT-2023-BDCN | DH_CQ_BD_BDG_2023 | 2023 | 49 | 2 | 14 | 0 | 33/49 |
| IMT-2024-BDCN | DH_CQ_CK_NG_7510211_2024 | 2024 | 54 | 2 | 14 | 0 | 47/54 |
| IMT-2026-BDCN | DH_CQ_CK_NG_7510211_2026 | 2026 | 63 | 4 | 13 | 0 | 44/63 |
| ISE-2023-HTCN | DH_CQ_CK_KTH_2023 | 2023 | 48 | 1 | 30 | 0 | 43/48 |
| ISE-2024-HTCN | DH_CQ_QL_NG_7520118_2024 | 2024 | 48 | 1 | 29 | 0 | 46/48 |
| ISE-2026-HTCN | DH_CQ_QL_NG_7520118_2026 | 2026 | 55 | 2 | 24 | 0 | 45/55 |
| LSC-2023-LQLCCU | DH_CQ_CK_LQC_2023 | 2023 | 48 | 1 | 30 | 0 | 41/48 |
| LSC-2024-LQLCCU | DH_CQ_QL_NG_7510605_2024 | 2024 | 48 | 1 | 26 | 0 | 46/48 |
| LSC-2026-LQLCCU | DH_CQ_QL_NG_7510605_2026 | 2026 | 61 | 6 | 20 | 2 | 42/61 |
| MCE-2023-CDT | DH_CQ_CK_COD_2023 | 2023 | 57 | 4 | 37 | 1 | 34/57 |
| MCE-2024-CDT | DH_CQ_CK_NG_7520114_2024 | 2024 | 66 | 7 | 42 | 2 | 41/66 |
| MCE-2026-CDT | DH_CQ_CK_NG_7520114_2026 | 2026 | 80 | 8 | 36 | 2 | 43/80 |
| ME-2023-KTCK | DH_CQ_CK_CK1_2023 | 2023 | 54 | 2 | 20 | 0 | 38/54 |
| ME-2024-KTCK | DH_CQ_CK_NG_7520103_2024 | 2024 | 54 | 2 | 23 | 0 | 46/54 |
| ME-2026-KTCK | DH_CQ_CK_NG_7520103_2026 | 2026 | 71 | 4 | 18 | 0 | 48/71 |
| MSE-2023-KTVL | DH_CQ_VL_VL1_2023 | 2023 | 108 | 6 | 47 | 0 | 34/108 |
| MSE-2023-KTVL-VKH | DH_CQ_VL_VKH_2023 | 2023 | 63 | 3 | 29 | 0 | 34/63 |
| MSE-2023-KTVL-VKN | DH_CQ_VL_VKN_2023 | 2023 | 58 | 3 | 30 | 0 | 34/58 |
| MSE-2023-KTVL-VPO | DH_CQ_VL_VPO_2023 | 2023 | 57 | 3 | 37 | 0 | 34/57 |
| MSE-2023-KTVL-VSI | DH_CQ_VL_VSI_2023 | 2023 | 64 | 3 | 25 | 0 | 34/64 |
| MSE-2024-KTVL | DH_CQ_VL_NG_7520309_2024 | 2024 | 119 | 13 | 60 | 5 | 36/119 |
| MSE-2026-KTVL | DH_CQ_VL_NG_7520309_2026 | 2026 | 99 | 9 | 53 | 5 | 38/99 |
| NAE-2023-KTTT | DH_CQ_GT_TAU_2023 | 2023 | 51 | 3 | 25 | 0 | 40/51 |
| NAE-2024-KTTT | DH_CQ_GT_NG_7520122_2024 | 2024 | 59 | 3 | 25 | 0 | 43/59 |
| NAE-2026-KTTT | DH_CQ_GT_NG_7520122_2026 | 2026 | 62 | 4 | 25 | 0 | 42/62 |
| NE-2026-KTHN | DH_CQ_UD_NG_7520402_2026 | 2026 | 66 | 4 | 17 | 0 | 43/66 |
| NR-2023-QLTNMT | DH_CQ_MO_QM1_2023 | 2023 | 72 | 4 | 28 | 0 | 36/72 |
| NR-2024-QLTNMT | DH_CQ_MO_NG_7850101_2024 | 2024 | 62 | 4 | 36 | 0 | 42/62 |
| NR-2026-QLTNMT | DH_CQ_MO_NG_7850101_2026 | 2026 | 88 | 9 | 34 | 2 | 38/88 |
| NRE-2025-KTTNTN | DH_CQ_MO_NG_7850102_2025 | 2025 | 71 | 6 | 14 | 2 | 42/71 |
| NRE-2026-KTTNTN | DH_CQ_MO_NG_7850102_2026 | 2026 | 80 | 7 | 13 | 2 | 42/80 |
| PE-2023-KTDK | DH_CQ_DC_DK1_2023 | 2023 | 52 | 3 | 55 | 0 | 41/52 |
| PE-2024-KTDK | DH_CQ_DC_NG_7520604_2024 | 2024 | 54 | 2 | 55 | 0 | 45/54 |
| PE-2026-KTDK | DH_CQ_DC_NG_7520604_2026 | 2026 | 60 | 4 | 33 | 0 | 45/60 |
| RE-2026-KTDS | DH_CQ_GT_NG_7520135_2026 | 2026 | 89 | 6 | 19 | 0 | 43/89 |
| SCE-2026-KTBD | DH_CQ_VL_NG_7520315_2026 | 2026 | 74 | 4 | 19 | 0 | 44/74 |
| TC-2023-CNDM | DH_CQ_CK_CDM_2023 | 2023 | 53 | 2 | 18 | 0 | 44/53 |
| TC-2024-CNDM | DH_CQ_CK_NG_7540204_2024 | 2024 | 53 | 2 | 18 | 0 | 46/53 |
| TC-2026-CNDM | DH_CQ_CK_NG_7540204_2026 | 2026 | 63 | 3 | 15 | 0 | 46/63 |
| TE-2023-KTD | DH_CQ_CK_DET_2023 | 2023 | 52 | 2 | 19 | 0 | 44/52 |
| TE-2024-KTD | DH_CQ_CK_NG_7520312_2024 | 2024 | 52 | 2 | 19 | 0 | 45/52 |
| TE-2026-KTD | DH_CQ_CK_NG_7520312_2026 | 2026 | 63 | 3 | 15 | 0 | 46/63 |
| TRE-2023-XDCTGT | DH_CQ_XD_XGT_2023 | 2023 | 49 | 2 | 28 | 0 | 45/49 |
| TRE-2024-XDCTGT | DH_CQ_XD_NG_7580205_2024 | 2024 | 51 | 2 | 28 | 0 | 45/51 |
| TRE-2026-XDCTGT | DH_CQ_XD_NG_7580205_2026 | 2026 | 69 | 8 | 26 | 2 | 40/69 |

Phép soát này kiểm tra cấu trúc và độ bao phủ, không kiểm chứng đúng sai của từng quy tắc đào tạo hay dữ liệu nguồn.

## Đối chiếu cách lưu môn và khối

- Chương trình có ít nhất một môn không nằm trong khối gốc phạm vi danh sách: 132/132.
- Tổng liên kết môn–chương trình không nằm trong khối gốc phạm vi danh sách: 6060.
- Tổng liên kết môn–chương trình có ít nhất một phân loại (category): 8484.

Không nằm trong khối gốc là một quan sát dữ liệu, chưa đủ để kết luận môn bắt buộc: còn cần xét điều kiện tốt nghiệp, phân loại và quy tắc chương trình.

| Mã chương trình | Tổng môn | Trong khối gốc danh sách | Ngoài khối gốc danh sách | Có phân loại |
| --- | ---: | ---: | ---: | ---: |
| AE-2023-KTHK | 66 | 20 | 46 | 64 |
| AE-2024-KTHK | 69 | 23 | 46 | 67 |
| AE-2026-KTHK | 74 | 28 | 46 | 72 |
| AR-2023-KT | 54 | 12 | 42 | 52 |
| AR-2024-KT | 56 | 14 | 42 | 54 |
| AR-2026-KT | 68 | 27 | 41 | 66 |
| AUT-2023-KTOT | 53 | 6 | 47 | 51 |
| AUT-2024-KTOT | 54 | 7 | 47 | 52 |
| AUT-2026-KTOT | 94 | 51 | 43 | 92 |
| BA-2025-QTKD | 66 | 26 | 40 | 64 |
| BA-2026-QTKD | 85 | 41 | 44 | 82 |
| BT-2023-CNSH | 54 | 9 | 45 | 52 |
| BT-2024-CNSH | 59 | 12 | 47 | 57 |
| BT-2026-CNSH | 65 | 17 | 48 | 63 |
| CA-2023-DKTDH | 62 | 15 | 47 | 60 |
| CA-2024-DKTDH | 62 | 16 | 46 | 60 |
| CA-2026-DKTDH | 69 | 23 | 46 | 67 |
| CE-2023-KTMT | 66 | 23 | 43 | 64 |
| CE-2024-KTMT | 65 | 23 | 42 | 63 |
| CE-2026-KTMT | 73 | 31 | 42 | 71 |
| CEM-2024-KTEXD | 55 | 10 | 45 | 53 |
| CEM-2026-KTEXD | 63 | 17 | 46 | 61 |
| CHE-2023-KTHH | 76 | 30 | 46 | 74 |
| CHE-2024-KTHH | 88 | 42 | 46 | 86 |
| CHE-2026-KTHH | 96 | 49 | 47 | 94 |
| CM-2023-CNVLXD | 49 | 2 | 47 | 47 |
| CM-2024-CNVLXD | 51 | 5 | 46 | 49 |
| CM-2026-CNVLXD | 60 | 12 | 48 | 58 |
| COE-2023-XDCTB | 49 | 2 | 47 | 47 |
| COE-2024-XDCTB | 51 | 4 | 47 | 49 |
| COE-2026-XDCTB | 63 | 16 | 47 | 61 |
| CS-2023-KHMT | 96 | 57 | 39 | 94 |
| CS-2024-KHMT | 90 | 51 | 39 | 88 |
| CS-2026-KHMT | 98 | 59 | 39 | 96 |
| CVE-2023-KTXD | 52 | 6 | 46 | 50 |
| CVE-2024-KTXD | 54 | 8 | 46 | 52 |
| CVE-2026-KTXD | 65 | 18 | 47 | 63 |
| DM-2023-2DK | 91 | 35 | 56 | 89 |
| DM-2023-2DT | 86 | 30 | 56 | 84 |
| DM-2023-2KD | 91 | 35 | 56 | 89 |
| DM-2023-2KT | 83 | 30 | 53 | 81 |
| DM-2023-2TD | 86 | 30 | 56 | 84 |
| DM-2023-2TK | 83 | 30 | 53 | 81 |
| DM-2023-THK | 79 | 26 | 53 | 77 |
| DM-2024-THK | 88 | 37 | 51 | 86 |
| DS-2024-KHDL | 61 | 18 | 43 | 59 |
| DS-2026-KHDL | 68 | 25 | 43 | 66 |
| EE-2023-KTDIEN | 69 | 22 | 47 | 67 |
| EE-2024-KTDIEN | 70 | 24 | 46 | 68 |
| EE-2026-KTDIEN | 77 | 30 | 47 | 75 |
| EM-2023-CKT | 70 | 23 | 47 | 68 |
| EM-2024-CKT | 65 | 18 | 47 | 63 |
| EM-2026-CKT | 66 | 20 | 46 | 64 |
| ENV-2023-KTMTR | 63 | 20 | 43 | 61 |
| ENV-2024-KTMTR | 69 | 26 | 43 | 67 |
| ENV-2026-KTMTR | 77 | 34 | 43 | 75 |
| EP-2023-VLKT | 84 | 43 | 41 | 82 |
| EP-2024-VLKT | 65 | 25 | 40 | 63 |
| EP-2026-VLKT | 75 | 35 | 40 | 73 |
| ET-2023-DTVT | 67 | 20 | 47 | 65 |
| ET-2024-DTVT | 67 | 21 | 46 | 65 |
| ET-2026-DTVT | 74 | 28 | 46 | 72 |
| FT-2023-CNTP | 59 | 11 | 48 | 57 |
| FT-2024-CNTP | 58 | 10 | 48 | 56 |
| FT-2026-CNTP | 66 | 17 | 49 | 64 |
| GE-2023-KTDC | 69 | 25 | 44 | 67 |
| GE-2024-KTDC | 64 | 19 | 45 | 62 |
| GE-2026-KTDC | 68 | 22 | 46 | 66 |
| GEO-2023-TDBD | 48 | 2 | 46 | 46 |
| GEO-2024-TDBD | 50 | 4 | 46 | 48 |
| GEO-2026-TDBD | 59 | 12 | 47 | 57 |
| GTE-2024-DKTXD | 55 | 6 | 49 | 53 |
| GTE-2026-DKTXD | 62 | 17 | 45 | 60 |
| HE-2024-KTN | 62 | 18 | 44 | 59 |
| HE-2026-KTN | 75 | 26 | 49 | 73 |
| HWE-2023-XDCTT | 49 | 2 | 47 | 47 |
| HWE-2024-XDCTT | 51 | 4 | 47 | 49 |
| HWE-2026-XDCTT | 60 | 12 | 48 | 58 |
| ICD-2023-TKVM | 61 | 15 | 46 | 59 |
| ICD-2024-TKVM | 61 | 15 | 46 | 59 |
| ICD-2026-TKVM | 68 | 21 | 47 | 66 |
| IE-2023-KTCSHT | 49 | 2 | 47 | 47 |
| IE-2024-KTCSHT | 51 | 4 | 47 | 49 |
| IE-2026-KTCSHT | 62 | 15 | 47 | 60 |
| IM-2023-QLCN | 77 | 35 | 42 | 75 |
| IM-2024-QLCN | 77 | 35 | 42 | 75 |
| IM-2026-QLCN | 92 | 49 | 43 | 90 |
| IMT-2023-BDCN | 49 | 2 | 47 | 47 |
| IMT-2024-BDCN | 54 | 5 | 49 | 52 |
| IMT-2026-BDCN | 63 | 17 | 46 | 61 |
| ISE-2023-HTCN | 48 | 0 | 48 | 46 |
| ISE-2024-HTCN | 48 | 0 | 48 | 46 |
| ISE-2026-HTCN | 55 | 8 | 47 | 53 |
| LSC-2023-LQLCCU | 48 | 0 | 48 | 46 |
| LSC-2024-LQLCCU | 48 | 0 | 48 | 46 |
| LSC-2026-LQLCCU | 61 | 17 | 44 | 59 |
| MCE-2023-CDT | 57 | 13 | 44 | 55 |
| MCE-2024-CDT | 66 | 23 | 43 | 64 |
| MCE-2026-CDT | 80 | 35 | 45 | 78 |
| ME-2023-KTCK | 54 | 5 | 49 | 52 |
| ME-2024-KTCK | 54 | 5 | 49 | 52 |
| ME-2026-KTCK | 71 | 20 | 51 | 69 |
| MSE-2023-KTVL | 108 | 70 | 38 | 106 |
| MSE-2023-KTVL-VKH | 63 | 17 | 46 | 61 |
| MSE-2023-KTVL-VKN | 58 | 10 | 48 | 56 |
| MSE-2023-KTVL-VPO | 57 | 10 | 47 | 55 |
| MSE-2023-KTVL-VSI | 64 | 17 | 47 | 62 |
| MSE-2024-KTVL | 119 | 80 | 39 | 117 |
| MSE-2026-KTVL | 99 | 59 | 40 | 97 |
| NAE-2023-KTTT | 51 | 9 | 42 | 49 |
| NAE-2024-KTTT | 59 | 14 | 45 | 57 |
| NAE-2026-KTTT | 62 | 18 | 44 | 60 |
| NE-2026-KTHN | 66 | 20 | 46 | 64 |
| NR-2023-QLTNMT | 72 | 27 | 45 | 70 |
| NR-2024-QLTNMT | 62 | 18 | 44 | 60 |
| NR-2026-QLTNMT | 88 | 48 | 40 | 86 |
| NRE-2025-KTTNTN | 71 | 27 | 44 | 61 |
| NRE-2026-KTTNTN | 80 | 36 | 44 | 70 |
| PE-2023-KTDK | 52 | 5 | 47 | 50 |
| PE-2024-KTDK | 54 | 7 | 47 | 52 |
| PE-2026-KTDK | 60 | 14 | 46 | 58 |
| RE-2026-KTDS | 89 | 44 | 45 | 87 |
| SCE-2026-KTBD | 74 | 28 | 46 | 72 |
| TC-2023-CNDM | 53 | 5 | 48 | 51 |
| TC-2024-CNDM | 53 | 5 | 48 | 51 |
| TC-2026-CNDM | 63 | 15 | 48 | 61 |
| TE-2023-KTD | 52 | 5 | 47 | 50 |
| TE-2024-KTD | 52 | 5 | 47 | 50 |
| TE-2026-KTD | 63 | 15 | 48 | 61 |
| TRE-2023-XDCTGT | 49 | 2 | 47 | 47 |
| TRE-2024-XDCTGT | 51 | 4 | 47 | 49 |
| TRE-2026-XDCTGT | 69 | 27 | 42 | 67 |
