# Báo cáo công bố orders

## R1 · Chất lượng và đối soát

Nguồn số liệu: [quality.json](../results/quality.json), [integration.json](../results/integration.json), [gate.json](../results/gate.json).

Trên dữ liệu integration, Accuracy (Q01) có 32/4.059 đơn vị lỗi và Consistency (Q02) có 13/2.000 đơn vị lỗi, cả hai áp dụng `HOLD`. Completeness (Q03) có 9/4.252 lỗi và Validity (Q04) có 22/4.252 lỗi, áp dụng `QUARANTINE`. Uniqueness (Q05) có 162/4.090 lỗi với action `WARN`, còn Timeliness (Q06) có 60/4.252 lỗi nhưng vẫn `PASS` do tỷ lệ đạt 98,59%. Nếu nâng severity Q05 từ WARN lên ERROR, lỗi trùng lặp sẽ dẫn đến HOLD thay vì cảnh báo. Gold cần đối soát số dòng và số tiền theo cutoff, ngày, vùng và tiền tệ để phát hiện sai lệch từng nhóm mà tổng toàn bảng có thể che khuất. Trong ca HOLD, đơn O-1042 có giá trị Silver 240.000 VND nhưng candidate là 480.000 VND, khiến tổng nhóm lệch từ 460.000 lên 700.000 VND và pointer vẫn giữ `gold-prev`.

## R2 · Nguồn đối chứng

Nguồn số liệu: [quarantine.jsonl](../results/quarantine.jsonl), [order_events.jsonl](../data/integration/order_events.jsonl), [payments_ledger.csv](../data/integration/payments_ledger.csv), [score_public.json](../results/score_public.json).

Đơn `O-00141`, source_seq 2, bị Q01 phát hiện với mã `ACCURACY_MISMATCH`, ingest_id `orders:0:816` và raw_ref `order_events.jsonl#L817`. Dòng nguồn 817 ghi số tiền 261.500 VND, trong khi ledger của cùng đơn và source_seq ghi 261.000 VND, chênh lệch 500 VND. Bản ghi vượt qua Q04 vì số tiền là số nguyên không âm, trạng thái `paid` và tiền tệ `VND` hợp lệ. Điều này cho thấy validity chỉ kiểm tra dữ liệu có đúng quy tắc hay không, còn accuracy cần đối chiếu với nguồn đáng tin cậy như sổ kế toán, hệ thống thanh toán hoặc chứng từ giao dịch. Kết quả chấm công khai đạt 84/85 điểm, trong đó `R2.integration` đạt 1/2 điểm với một phép kiểm chưa đạt. Vì vậy, chưa thể kết luận toàn bộ kiểm tra tích hợp đã thành công.

## R3 · Hợp đồng và RACI

Nguồn số liệu: [results.xml](../results/ci/results.xml), [summary.json](../results/ci/summary.json), [ownership.yaml](../contracts/ownership.yaml).

JUnit ghi nhận `minor_rename` bị chặn bởi `BREAKING_REQUIRES_MAJOR` vì đổi tên `status` thành `order_status` là thay đổi phá tương thích. Ca `major_unapproved` bị chặn bởi `MISSING_CONSUMER_APPROVAL`, còn `major_approved` đạt `MIGRATION_VERIFIED` khi đủ phê duyệt, migration và fixture hợp lệ. Em đề xuất bổ sung `order_status` dạng optional ở phiên bản 1.5.0, duy trì hai cột song song trong 30 ngày và loại bỏ `status` tại phiên bản 2.0.0. Ba consumer `revenue_dashboard`, `cancel_training_set` và `orders_agent` cần phê duyệt đúng phiên bản và SHA-256 của candidate trước khi chuyển đổi. RACI: `orders_owner` (A), `orders_steward` và `platform_custodian` (R), `privacy_officer` và ba consumer (C).

## R4 · Lineage và độ phủ

Nguồn số liệu: [deck/events.jsonl](../results/lineage/deck/events.jsonl), [deck/impact.json](../results/lineage/deck/impact.json), [full/impact.json](../results/lineage/full/impact.json).

Trong ca deck, job `normalize_orders` có run ID `7924f02e-8cad-5692-bb04-7b3993fccb16`, phát START và COMPLETE với input version `delta:14`. Đường lineage là `source.orders/status` → `bronze.order_events/after.status` → `silver.orders/status` → `serving.orders_agent/order_status`. Coverage 2/3 cho thấy tác động từ source tới view là `POSSIBLE_IMPACT`, nhưng từ Bronze tới view vẫn là `CONFIRMED_IMPACT` vì hai cạnh phía sau đã được quan sát. Khi bổ sung cặp START và COMPLETE hợp lệ của `ingest_orders` cùng column lineage từ source tới Bronze, ca full đạt coverage 3/3 và xác nhận `CONFIRMED_IMPACT` từ source tới view.

## R5 · Quyền đọc và lưu giữ

Nguồn số liệu: [audit.jsonl](../results/audit.jsonl), [access.json](../results/access.json), [pii.json](../results/pii.json), [LEGAL_NOTES](../docs/LEGAL_NOTES.md).

Request `req-01` của `agent_north` được `ALLOW_REGION`, trả một đơn O-1042 thuộc NORTH qua một truy vấn SQL, còn `req-03` bị `REGION_DENIED` khi yêu cầu SOUTH và không thực thi SQL. Detector ghi nhận 78 true positive, 0 false positive, 0 false negative, precision và recall đều đạt 100% với `errors` rỗng trên tập kiểm tra công khai. Nhãn hợp đồng vẫn bảo vệ họ tên, email, điện thoại, CCCD và hạn chế công bố mã khách hàng ngay cả khi detector bỏ sót. Theo Điều 2 khoản 1, 11 của Luật 91/2025/QH15 và Điều 3 khoản 1, 7, 11 của Nghị định 356/2025/NĐ-CP, cần bảo vệ cả thông tin định danh trực tiếp và dữ liệu có thể liên kết với cá nhân. View giới hạn projection, che email, xử lý PII trong ghi chú và lọc vùng nhưng chưa bảo đảm khử nhận dạng hoàn toàn. Em đề xuất giữ quarantine tối đa 30 ngày để đối soát và phát lại, xóa sớm khi hoàn thành mục đích và kiểm soát ngoại lệ có phê duyệt, dựa trên Điều 3 khoản 2–4, Điều 14 khoản 1, 3 của Luật và Điều 9 khoản 2 điểm b–c của Nghị định theo LEGAL_NOTES.
