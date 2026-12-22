# online — RCA trực tuyến chế độ (b)

Thiết kế, lý do và giới hạn: repo RCA `results/T-073/thiet-ke.md`. Chế độ (b): mốc t lấy từ thời điểm cảnh báo
(`startsAt`), không dùng mốc tiêm.

| File | Chạy bằng | Việc |
|---|---|---|
| `webhook_receiver.py` | ubuntu | nhận webhook Grafana, ghi spool chỉ-ghi-thêm kèm giờ nhận; không xử lý |
| `incidents.py` | (thư viện) | bản ghi I1 (t̂ từ `startsAt`), gom sự cố theo `T072-gom-1` |
| `orchestrator.py` | ubuntu (+sudo) | đọc spool → chờ t̂+600+F → stage → P7 → bổ sung → V082 → kiểm đầu vào → G1 |
| `stage_b.py` | root | gói `[t̂−600, t̂+600)` như `rca/lib/stage_m1.py`, chốt file chống quay vòng |
| `check_core_input.py` | root | dữ liệu lõi thực nhận (t, N/A, số span/log/metric, nguồn không phủ) |
| `g1_b.py` | root | G1 (hàm của `sau_v082.py`) + khối `che_do_b` → `rca/results/online-*` (cấm ghi bộ `dev`) |
| `paired_d_watcher.py` | root | tiến trình riêng: sự cố nào xong V082 thì chạy phương pháp mới ([`paired-d.lock`](../paired-d.lock)) → `rca/results/paired-d-001/<ca>.json`; lỗi của nó không ảnh hưởng V082 |
| `check_old_case.py` | root | phép kiểm trên ca cũ: so hash gói, đầu vào, đầu ra, G1 |

Không file nào đọc sổ tiêm, tên ô hay đáp án.

## Chạy (exp-obs)

    # bộ nhận: container trên mạng Docker của Grafana (Minh duyệt cách (b), 20/11), project Compose riêng
    # file env CỦA LƯỢT (RCA_WEBHOOK_IMAGE, RCA_SPOOL_DIR), dùng cho mọi lệnh compose của bộ này
    install -d -m 0700 /srv/flashticket-rca/runs/<lượt>/spool      # tạo trước bằng ubuntu (create_host_path: false)
    cd /opt/flashticket-rca/observability/alert-receiver; E=/srv/flashticket-rca/runs/<lượt>/receiver.env
    docker compose -p rca-canh-bao --env-file $E -f rca-webhook.compose.yaml up -d
    # Grafana integration (webhook): http://rca-webhook:8080/canh-bao
    # dừng: docker compose -p rca-canh-bao --env-file $E -f rca-webhook.compose.yaml stop   (spool giữ trên host;
    # bộ nhận nhẹ bo-nhan-nhe chạy liên tục ở bo-nhan-nhe.compose.yaml, cùng project: không dùng down/--remove-orphans)
    # chi tiết, cả bộ nhận E3 của T-072: repo RCA results/T-073/trien-khai-bo-nhan.md
    # bộ điều phối
    cd /opt/flashticket-rca
    RCA_ONLINE_OUT=/srv/flashticket-rca/runs/<ngày>-online python3 -B /opt/flashticket-rca/rca/online/orchestrator.py chay \
        --ra /srv/flashticket-rca/rca/results/online-<lượt> [--khoi-tao chep:/srv/flashticket-rca/rca/results/dev]
    # dừng: touch /srv/flashticket-rca/runs/<ngày>-online/STOP  (không bắt đầu bước mới)

Phương pháp mới (T-087), chạy song song với bộ điều phối, `<lượt>` là thư mục mới dưới `runs/`:

    L=/srv/flashticket-rca/runs/<lượt>; mkdir $L
    sudo -n env OPENBLAS_NUM_THREADS=1 PYTHONUTF8=1 setsid -f nohup /srv/flashticket-rca/rca/venv/bin/python -B -u \
      /opt/flashticket-rca/rca/online/paired_d_watcher.py <RCA_ONLINE_OUT> /srv/flashticket-rca/rca/results/paired-d-001 $L/tam <t nhỏ nhất> \
      > $L/watcher.log 2>&1 < /dev/null
    # dừng: sudo touch /srv/flashticket-rca/rca/results/paired-d-001/DUNG   (xong ca đang chạy thì thoát; xóa DUNG trước khi chạy lại)
    # chạy lại một ca: xóa <ca>.json của ca đó

Kiểm trên ca cũ (dev):

    cd /opt/flashticket-rca   # các lệnh dưới chạy từ gốc repo
    sudo python3 -B rca/online/check_old_case.py chuan-bi --ca <mã cũ>
    RCA_ONLINE_OUT=/srv/flashticket-rca/runs/<ngày>-online-dev RCA_M1_ROOT=/srv/flashticket-rca/rca/online-dev \
      python3 -B rca/online/orchestrator.py mot --t <t của gói cũ> --ra /srv/flashticket-rca/rca/results/online-dev-001 \
      --dev-capture /srv/flashticket-rca/rca/online-dev/sim-capture/<mã cũ> --dev-prom /srv/flashticket-rca/rca/cases/<mã cũ>/prometheus.json \
      --dev-bo-sung /srv/flashticket-rca/rca/bo-sung/<mã cũ>/prometheus-bo-sung.json
    sudo python3 -B rca/online/check_old_case.py so --ca <mã cũ> --moi <mã mới> \
      --g1-cu /srv/flashticket-rca/rca/results/dev --g1-moi /srv/flashticket-rca/rca/results/online-dev-001
