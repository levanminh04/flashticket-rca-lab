# Luật cảnh báo

Grafana nạp mọi file `.yaml`/`.yml` ở thư mục này khi khởi động (compose gắn `./grafana/provisioning` vào Grafana).

- `rules.yaml`: 11 luật (p95 và tỷ lệ 5xx theo route gateway `booking`, `event`, `payment`, `ticket`;
  liveness; 2 luật mất quan sát), nhóm `canh-bao`, nhịp 10 s, folder "Cảnh báo FlashTicket", và contact point
  `t072-bo-nhan-nhe` (`http://bo-nhan-nhe:9172/t072`, bộ nhận ở `../../../alert-receiver/bo-nhan-nhe.compose.yaml`).
- File được đổi tên từ `t072-luat.yaml`. Bản đó sinh bởi `results/T-072/sinh_luat_grafana.py` (repo RCA) từ `bieu-thuc.json`
  (T072-bieu-thuc-1) và `nguong.json` (sha256 c8f448543c2f…, tính máy móc từ E2 theo T072-chon-nguong-2). Đợt dọn 11/2026
  chỉ đổi `folder` và tên nhóm; biểu thức, ngưỡng, UID, `title`, nhãn và đích gửi giữ nguyên. Không sửa tay phần khác.
- UID `t072-*` và nhãn `t072_*` **giữ tên cũ**: `rca/online/incidents.py` lấy mã luật từ nhãn `t072_uid`, lớp sự cố từ
  `t072_loai`; hồ sơ cũ ở repo RCA (E3, E5) dẫn theo UID.
- `title` đổi sang tên đọc được (T-077, 11/2026); chỉ `title` đổi, biểu thức, ngưỡng, UID, nhãn, đích gửi giữ nguyên.
  An toàn với nhánh `rulename` của `incidents.ma_luat`: Grafana 13.3.0 giữ nhãn tự đặt của luật (gồm `t072_uid`) trên
  cảnh báo `DatasourceError` (`pkg/services/ngalert/state/cache.go` `expandAnnotationsAndLabels`, `compat.go`
  `errorAlert`; phép thử cùng digest image trên laptop: repo RCA `results/T-077/thu-grafana/`), và các luật đặt
  `noDataState` OK/Alerting nên không sinh `DatasourceNoData`. Đổi `title` làm
  fingerprint của cảnh báo mới khác cảnh báo cũ (`alertname` = `title`); ca đã lưu không đổi.
- Định tuyến đặt ở từng luật (`notification_settings`), không đổi cây chính sách thông báo hiện có.
- Các file gỡ luật thử và hoàn tác của E3/E5 đã bỏ khỏi `main` (tag `truoc-don-2026-11`), sau khi kiểm luật thử và
  contact point `t073-webhook-e5` không còn trong Grafana.
