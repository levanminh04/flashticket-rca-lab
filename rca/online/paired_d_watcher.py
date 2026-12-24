#!/usr/bin/env python3
"""T-087: chạy phương pháp mới (paired + nền chia tại t₀) sau V082, bằng tiến trình riêng, bằng root trên exp-obs.

    python -B -u rca/online/paired_d_watcher.py <RCA_ONLINE_OUT của bộ điều phối> <thư mục kết quả> <thư mục tạm> <t nhỏ nhất, epoch> [--mot-lan]

Đọc `<RCA_ONLINE_OUT>/su-co/*.json`; sự cố nào `trang_thai = xong` thì gọi `chay_mot.py` của gói phương pháp (rca/paired-d.lock).
Không sửa, không gọi, không chặn bộ điều phối; không ghi vào bộ kết quả của V082 (g1_b.py quét cả cây đó mỗi lần ghi).
Khởi động lại lúc nào cũng được: ca đã có kết quả thì bỏ qua. Dừng: tạo file DUNG trong thư mục kết quả.

Đồ thị dịch vụ (23/12): `<thư mục kết quả>/do-thi/<bản>/<ca>.json` chép đồ thị của bản cũ, chỉ đổi màu, số hạng và chữ. Ca đã
chạy phương pháp mới tô theo phương pháp mới (đỏ: hạng 1, cam: chỉ chậm theo); ca khác vẫn tô theo bản cũ và ghi rõ ở `theo`.
Ca có kết quả từ trước mà thiếu bảng xếp hạng thì chạy lại nếu còn dữ liệu thô; ca đã nén thì nạp bảng đã tính:
    python -B rca/online/paired_d_watcher.py --bo-sung <thư mục kết quả> <file {ca: bảng xếp hạng}>"""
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
DO_THI_CU = pathlib.Path('/srv/flashticket-rca/rca/results/online-demo-001/service-graph')
CA_THO = pathlib.Path('/srv/flashticket-rca/rca/cases')
BAN_V082 = 'V082-V066+H8a'
SEP = ' → '
DO, CAM, XAM, CANH = '#E02F44', '#FF9830', '#8E8E8E', '#999999'
CHU_CU = {'tự sinh': 'nghi là nguồn', 'kế thừa': 'chậm theo'}
THIEU = 'Có bất thường, bằng chứng chưa đủ'
TEN = {'workload': 'Lượng yêu cầu (kênh V082)', 'queue': 'Số đo của hàng đợi', 'log_loi': 'Log lỗi (kênh V082)'}
hong = set()  # ca chạy lại không được: giữ kết quả cũ, không thử mãi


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


def them_hang(x, bang, chi_tiet=lambda vi_tri, hang: []):
    """Thêm cả bảng xếp hạng vào kết quả. `xep_hang` (nơi đủ bằng chứng) giữ nguyên. Ca không nơi nào đủ bằng chứng thì
    hiện nơi hạng 1 kèm chữ "bằng chứng chưa đủ", thay cho "Chưa phân giải"."""
    x['bang_xep_hang'] = [dict(hang=g['start'], den=g['end'], tang=g['tier'], vi_tri=g['locations'], diem=float(g['key'][0]))
                          for g in bang]
    co = [g for g in x['bang_xep_hang'] if g['tang'] == 2]
    if x['xep_hang'] or not co or co[0]['hang'] != 1:
        return x
    ten = lambda g: ', '.join(g['vi_tri'])
    k = x['so_sanh'][-1]
    sau = '; '.join(f'{g["hang"]}. {ten(g)}' for g in co[1:5])
    k['nguyen_nhan'] = f'Hạng 1: {ten(co[0])}, bằng chứng chưa đủ'
    k['ghi_chu'] = k['ghi_chu'].split(' Có dấu hiệu bất thường nhưng')[0] + (f' Hạng sau: {sau}.' if sau else '')
    x['bang_chung'] = [r for g in co[:5] for v in g['vi_tri'] for r in (chi_tiet(v, g['hang']) or [
        dict(hang=g['hang'], vi_tri=v, dau_hieu='—', chi_tiet='', truoc='—', sau='—', nguong='—', vuot='—', vi_sao=THIEU,
             diem=round(g['diem'], 1))])]
    return x


def dau_hieu(m, y, kq, vi_tri, hang):
    """Hai dấu hiệu mạnh nhất của một nơi chưa đủ bằng chứng, cùng cột với bảng "vì sao chọn vị trí này"."""
    ket = []
    ds = [c for c in kq['channels'] if c['loc'] == vi_tri and c['state'] == 'unknown' and not c.get('excluded')]
    for c in sorted(ds, key=lambda c: -c['s'])[:2]:
        s, k, ten = y['signals'].get(c['key']), c['key'].split('|'), m.LOAI.get(c['type']) or TEN.get(c['type'])
        gia = [m.so(s, s[v]) for v in ('before', 'after', 'h')] if s else ['—'] * 3
        ket.append(dict(hang=hang, vi_tri=vi_tri, dau_hieu=ten or 'Độ trễ một thao tác (kênh V082)',
                        chi_tiet=(s['op'] or k[-3]) if s else '' if ten else c['type'], truoc=gia[0], sau=gia[1], nguong=gia[2],
                        vuot=m.vuot(s), vi_sao=THIEU, diem=round(c['s'], 1)))
    return ket


def mot_ca(ca, t, ra, tam):
    """Tiến trình con: đúng các bước của chay_mot.py trong gói đã khóa, thêm bảng xếp hạng đầy đủ vào kết quả."""
    sys.path.insert(0, str(GOI))
    import chay_mot as m
    import nhanh
    tam.mkdir(parents=True, exist_ok=False)
    nhanh.bat()
    w, y, kq = m.tinh(ca, t, tam)

    x = them_hang(m.trinh_bay(ca, t, w, y, kq), kq['ranking'], lambda vi_tri, hang: dau_hieu(m, y, kq, vi_tri, hang))
    ghi(ra, x)
    print(ca, x['ket_luan'] or x['so_sanh'][-1]['nguyen_nhan'], 't0', x['t0'] and x['t0'] - t, flush=True)


def to_cu(g, ban):
    """Ca chưa có kết quả phương pháp mới: giữ màu và hạng của bản cũ, chỉ đổi chữ."""
    for n in g['nut']:
        n['secondarystat'] = CHU_CU.get(n['secondarystat'], n['secondarystat'])
    for c in g['canh']:
        c.update(color=CANH, thickness=1)
    g['theo'] = 'tô theo V082' if ban == BAN_V082 else f'tô theo {ban}'
    return g


def to_moi(g, x):
    """Đỏ: hạng 1 (đường gọi thì đỏ cả đường và hai đầu). Cam: chỉ chậm theo. Xám: còn lại."""
    bang = x.get('bang_xep_hang') or [dict(hang=a['rank'], tang=1, vi_tri=[a['location']]) for a in x['xep_hang']]
    o = {v: h for h in bang for v in h['vi_tri']}
    nhat = [v for v, h in o.items() if h['hang'] == 1 and h['tang'] <= 2]
    thieu = ', bằng chứng chưa đủ' if nhat and o[nhat[0]]['tang'] == 2 else ''
    cham = {r['noi'] for r in x['lan_truyen']} | {v for v, h in o.items() if h['tang'] == 3}
    dau = {n: v for v in nhat if SEP in v for n in v.split(SEP)}
    chu = {1: 'có bằng chứng, hạng sau', 2: 'có bất thường, chưa rõ', 4: 'bình thường'}
    for n in g['nut']:
        v, h = n['id'], o.get(n['id'])
        so = f'#{h["hang"]}' if h and h['tang'] <= 3 else ''
        if v in nhat:
            mau, so, loi = DO, '#1', 'nghi là nguồn'
        elif v in dau:
            mau, so, loi = DO, '#1', 'nghi đường gọi'
        elif v in cham:
            mau, loi = CAM, 'chậm theo'
        else:
            mau, loi = XAM, chu.get(h['tang'], '') if h else 'bình thường'
        n.update(color=mau, mainstat=so, secondarystat=loi, detail__lop=loi + (f' {dau[v]}' if loi == 'nghi đường gọi' else '') + (thieu if mau == DO else ''),
                 detail__hang=h['hang'] if so and h else None)
    thay, chieu = set(), {c['source'] + SEP + c['target'] for c in g['canh']}
    for c in g['canh']:
        v, nguoc = c['source'] + SEP + c['target'], c['target'] + SEP + c['source']
        if nguoc not in chieu and (nguoc in o or nguoc in cham):  # trace chỉ có chiều ngược lại
            v = nguoc
        h = o.get(v)
        thay.add(v)
        c.update(color=DO if v in nhat else CAM if v in cham else CANH, thickness=5 if v in nhat else 2 if v in cham else 1)
        if h and h['tang'] <= 3:
            c['mainstat'] = f'#{h["hang"]} · ' + c['mainstat']
    g['ghi_chu'] += [{'muc': 'đường gọi hạng 1', 'so': None, 'chi_tiet': f'{v}: trace của ca không có cạnh này, chỉ tô hai đầu'}
                     for v in nhat if SEP in v and v not in thay]
    g['theo'] = 'tô theo phương pháp mới' + thieu
    return g


def do_thi(ra):
    """Dựng lại đồ thị khi thiếu, hoặc khi đồ thị của bản cũ hay kết quả của ca mới hơn."""
    for f in DO_THI_CU.glob('*/*.json'):
        ca, ban = f.stem, f.parent.name
        if not re.fullmatch('[a-f0-9]{8,12}', ca):
            continue
        p, q = ra / 'do-thi' / ban / f.name, ra / f.name
        try:
            if p.exists() and p.stat().st_mtime >= max(a.stat().st_mtime for a in (f, q) if a.exists()):
                continue
            g, x = json.loads(f.read_bytes()), json.loads(q.read_bytes()) if q.exists() else {}
            moi = ban == BAN_V082 and g['trang_thai'] == 'ok' and x.get('trang_thai') == 'xong' and (x['xep_hang'] or 'bang_xep_hang' in x)
            p.parent.mkdir(parents=True, exist_ok=True)
            ghi(p, to_moi(g, x) if moi else to_cu(g, ban))
        except (OSError, ValueError, KeyError) as e:
            log('đồ thị', ban, ca, 'LỖI', repr(e)[:200])


def bo_sung(ra, nguon):
    for ca, bang in json.loads(nguon.read_bytes()).items():
        p = ra / f'{ca}.json'
        x = json.loads(p.read_bytes())
        if x['trang_thai'] != 'xong' or 'bang_xep_hang' in x:
            continue
        mot_bac = [dict(location=v, rank=g['start']) for g in bang if g['tier'] == 1 for v in g['locations']]
        if mot_bac != x['xep_hang']:
            raise SystemExit(f'{ca}: bảng nạp vào khác kết quả đã lưu')
        ghi(p, them_hang(x, bang))
        log('bổ sung', ca)


def mot(ca, t, ra, tam, het=1500):
    d, p, s = tam / ca, ra / f'{ca}.json', time.time()
    if d.exists():
        shutil.rmtree(d)
    cu = trang_thai(p) == 'xong'  # chạy lại để thêm bảng xếp hạng: giữ kết quả cũ tới khi có kết quả mới
    if not cu:
        ghi(p, thong_bao(ca, 'Đang chạy, chờ khoảng 1–2 phút rồi tải lại trang', 'dang_chay'))
    try:
        r = subprocess.run(['nice', '-n', '8', sys.executable, '-B', __file__, '--mot-ca', ca, str(t), str(p), str(d)],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=het)
        out, ok = r.stdout.decode(errors='replace').strip(), r.returncode == 0
    except subprocess.TimeoutExpired:
        out, ok = 'quá thời gian', False
    if not ok and cu:
        hong.add(ca)
    elif not ok:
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
        s = trang_thai(ra / f'{ca}.json')
        if s not in ('xong', 'loi'):
            yield 1, a['t_hat'], ca
        elif s == 'xong' and ca not in hong and (CA_THO / ca / 'raw-traces.jsonl').exists() and 'bang_xep_hang' not in json.loads(
                (ra / f'{ca}.json').read_bytes()):
            yield 0, a['t_hat'], ca


def ca_cu(ra, tu):
    """Ca của danh sách V082 có trước phương pháp mới: ghi lời nói rõ là không chạy."""
    for c in json.loads(BO_V082.read_bytes())['su_co']:
        p = ra / f'{c["ma"]}.json'
        if (c.get('t_hat') or 0) < tu and not p.exists():
            ghi(p, thong_bao(c['ma'], 'Ca này có trước phương pháp mới, chưa chạy', 'khong_chay'))


def main():
    if sys.argv[1] == '--mot-ca':
        return mot_ca(sys.argv[2], int(sys.argv[3]), pathlib.Path(sys.argv[4]), pathlib.Path(sys.argv[5]))
    if sys.argv[1] == '--bo-sung':
        return bo_sung(pathlib.Path(sys.argv[2]), pathlib.Path(sys.argv[3]))
    online, ra, tam, tu = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), pathlib.Path(sys.argv[3]), int(sys.argv[4])
    kiem_goi()
    ra.mkdir(exist_ok=True)
    tam.mkdir(parents=True, exist_ok=True)
    ca_cu(ra, tu)
    log('bắt đầu canh', online, 'gói', GOI.name)
    while not (ra / 'DUNG').exists():
        do_thi(ra)
        ds = sorted(viec(online, ra, tu), reverse=True)  # ca chưa có kết quả trước, trong đó mới nhất trước: demo cần thấy ngay
        for _, _, ca in ds[1:]:
            if not (ra / f'{ca}.json').exists():
                ghi(ra / f'{ca}.json', thong_bao(ca, 'Đang xếp hàng, chờ ca mới hơn chạy xong', 'cho'))
        if ds:
            mot(ds[0][2], ds[0][1], ra, tam)
        elif '--mot-lan' in sys.argv:
            break
        else:
            time.sleep(5)
    log('dừng')


if __name__ == '__main__':
    main()
