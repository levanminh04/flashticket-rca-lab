#!/usr/bin/env python3
"""T-087: chạy phương pháp mới (paired + nền chia tại t₀) sau V082, bằng tiến trình riêng, bằng root trên exp-obs.

    python -B -u rca/online/paired_d_watcher.py <RCA_ONLINE_OUT của bộ điều phối> <thư mục kết quả> <thư mục tạm> <t nhỏ nhất, epoch> [--mot-lan]

Đọc `<RCA_ONLINE_OUT>/su-co/*.json`; sự cố nào `trang_thai = xong` thì gọi `chay_mot.py` của gói phương pháp (rca/paired-d.lock).
Không sửa, không gọi, không chặn bộ điều phối; không ghi vào bộ kết quả của V082 (g1_b.py quét cả cây đó mỗi lần ghi).
Khởi động lại lúc nào cũng được: ca đã có kết quả thì bỏ qua. Dừng: tạo file DUNG trong thư mục kết quả."""
import hashlib
import json
import pathlib
import re
import shutil
import subprocess
import sys
import time

LOCK = json.loads((pathlib.Path(__file__).resolve().parents[1] / 'paired-d.lock').read_text(encoding='utf-8'))
GOI = pathlib.Path(LOCK['ban_chup_tren_may'])
BO_V082 = pathlib.Path('/srv/flashticket-rca/rca/results/online-demo-001/du-lieu/V082-V066+H8a/chi-muc.json')


def log(*a):
    print(time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), *a, flush=True)


def kiem_goi():
    """Gói trên máy phải đúng từng file như khóa, không thừa file mã nào."""
    co = {str(p.relative_to(GOI)).replace('\\', '/') for p in GOI.rglob('*') if p.is_file()}
    if co != set(LOCK['tep']):
        raise SystemExit(f'gói {GOI} thừa hoặc thiếu file: {sorted(co ^ set(LOCK["tep"]))}')
    for ten, h in LOCK['tep'].items():
        if hashlib.sha256((GOI / ten).read_bytes()).hexdigest() != h:
            raise SystemExit(f'gói {GOI}: {ten} khác hash khóa')


def ghi(p, x):
    tam = p.with_suffix('.tam')
    tam.write_text(json.dumps(x, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    tam.chmod(0o644)
    tam.replace(p)


def thong_bao(ca, chu, trang_thai):
    """Nội dung bốn bảng khi chưa có kết quả, để Grafana hiện lời thay vì báo lỗi thiếu file."""
    return {'ca': ca, 'trang_thai': trang_thai,
            'so_sanh': [{'cach': 'Phương pháp mới', 'nguyen_nhan': chu, 'ghi_chu': ''}],
            'nen': [{'muc': 'Trạng thái', 'gia_tri': chu}],
            'bang_chung': [{'hang': 0, 'vi_tri': '—', 'dau_hieu': chu, 'chi_tiet': '', 'truoc': '', 'sau': '', 'nguong': '',
                            'vuot': '', 'vi_sao': '', 'diem': 0}],
            'lan_truyen': [{'noi': '—', 'dau_hieu': chu, 'chi_tiet': '', 'truoc': '', 'sau': '', 'vuot': '', 'do': '',
                            'diem': 0}]}


def trang_thai(p):
    try:
        return json.loads(p.read_bytes())['trang_thai']
    except (OSError, ValueError, KeyError):
        return None


def mot(ca, t, ra, tam, het=1500):
    d, p, s = tam / ca, ra / f'{ca}.json', time.time()
    if d.exists():
        shutil.rmtree(d)
    ghi(p, thong_bao(ca, 'Đang chạy, chờ khoảng 1–2 phút rồi tải lại trang', 'dang_chay'))
    try:
        r = subprocess.run(['nice', '-n', '8', sys.executable, '-B', str(GOI / 'chay_mot.py'), ca, str(t), str(p), str(d)],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=het)
        out, ok = r.stdout.decode(errors='replace').strip(), r.returncode == 0
    except subprocess.TimeoutExpired:
        out, ok = 'quá thời gian', False
    if not ok:
        ghi(p, dict(thong_bao(ca, 'Không chạy được, xem nhật ký', 'loi'), loi=out[-600:]))
    if d.exists():
        shutil.rmtree(d)
    log(ca, 'xong' if ok else 'LỖI', round(time.time() - s), 'giây', out[-600:])


def viec(online, ra, tu):
    for f in (online / 'su-co').glob('*.json'):
        try:
            a = json.loads(f.read_bytes())
        except (OSError, ValueError):
            continue
        ca = a.get('ma_ca_m1') or ''
        if a.get('trang_thai') != 'xong' or not re.fullmatch('[a-f0-9]{8}', ca) or a['t_hat'] < tu:
            continue
        if trang_thai(ra / f'{ca}.json') not in ('xong', 'loi'):
            yield a['t_hat'], ca


def ca_cu(ra, tu):
    """Ca của danh sách V082 có trước phương pháp mới: ghi lời nói rõ là không chạy."""
    for c in json.loads(BO_V082.read_bytes())['su_co']:
        p = ra / f'{c["ma"]}.json'
        if (c.get('t_hat') or 0) < tu and not p.exists():
            ghi(p, thong_bao(c['ma'], 'Ca này có trước phương pháp mới, chưa chạy', 'khong_chay'))


def main():
    online, ra, tam, tu = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), pathlib.Path(sys.argv[3]), int(sys.argv[4])
    kiem_goi()
    ra.mkdir(exist_ok=True)
    tam.mkdir(parents=True, exist_ok=True)
    ca_cu(ra, tu)
    log('bắt đầu canh', online, 'gói', GOI.name)
    while not (ra / 'DUNG').exists():
        ds = sorted(viec(online, ra, tu), reverse=True)  # ca mới nhất trước: demo cần thấy ngay
        for _, ca in ds[1:]:
            if not (ra / f'{ca}.json').exists():
                ghi(ra / f'{ca}.json', thong_bao(ca, 'Đang xếp hàng, chờ ca mới hơn chạy xong', 'cho'))
        if ds:
            mot(ds[0][1], ds[0][0], ra, tam)
        elif '--mot-lan' in sys.argv:
            break
        else:
            time.sleep(5)
    log('dừng')


if __name__ == '__main__':
    main()
