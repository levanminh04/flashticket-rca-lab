#!/usr/bin/env python3
"""T-068: build the four served dashboards from the T-065 L12 base (lab commit ab1c52c) — run on the laptop.

    py -3 -B observability/grafana/build_dashboards.py
    RCA_G1_BO=online-<lượt> py -3 -B observability/grafana/build_dashboards.py   (đổi nguồn hiển thị sang bộ trực tuyến)

RCA_G1_BO: bộ dữ liệu G1 dưới /srv/flashticket-rca/rca/results/ mà dashboard đọc (mặc định `dev`, I9 T-070).
Bản gốc ab1c52c ghi tên bộ `t065-l11-001` (BO_GOC): mọi URL `public/rca/t065-l11-001` và tên bộ trong ghi chú trang
"Bắt đầu" được đổi sang BO; script dừng nếu còn sót chuỗi BO_GOC. Hoàn tác: sinh lại không đặt biến.

Base files are read with `git show ab1c52c:<path>` so the result does not depend on the working tree.
Outputs (served; one provider per folder, see provisioning/dashboards/providers.yaml):
    dashboards/00-start-here/start.json               "Bắt đầu tại đây"
    dashboards/10-system/flashticket-he-thong.json    "Hệ thống FlashTicket"
    dashboards/20-incidents/rca-incidents.json         "RCA — sự cố"
    dashboards/30-replay/rca-replay.json               "RCA — phát lại có đáp án"
Old archived dashboards (90-archive/) were removed from main on 2026-11 (tag truoc-don-2026-11).
UIDs of existing dashboards are kept so old links keep working.
"""
import copy
import hashlib
import json
import os
import pathlib
import re
import subprocess

BASE_COMMIT = 'ab1c52c'
HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[1]
DASH = HERE / 'dashboards'
INF = {'type': 'yesoreyeram-infinity-datasource', 'uid': 'infinity-rca'}
PROM = {'type': 'prometheus', 'uid': 'prometheus'}
BO_GOC = 't065-l11-001'  # tên bộ trong bản gốc ab1c52c
BO_MAC_DINH = 'dev'
BO = os.environ.get('RCA_G1_BO', BO_MAC_DINH)
if not re.fullmatch(r'dev|online-[a-z0-9-]+|t0[0-9]{2}-[a-z0-9-]+', BO):
    raise SystemExit('RCA_G1_BO phải là dev, online-… hoặc tên bộ cũ dạng t0xx-…')
DATA = 'http://localhost:3000/public/rca/' + BO_GOC  # đổi sang BO ở write()
V082 = 'V082-V066+H8a'
NOTE = ('**Đồ thị dịch vụ (chỉ hiển thị).** Màu và “#hạng” theo phương pháp ghi ở tiêu đề đồ thị. '
        '**Đỏ: nghi là nguồn** (hạng 1; nếu là đường gọi thì đỏ cả đường và hai đầu). **Cam: chỉ chậm theo.** Xám: còn lại. '
        'Ca chưa chạy phương pháp mới thì tô theo V082. '
        '**Số trên cạnh là quan sát trace gốc trong cửa sổ ca, không phải đầu ra phương pháp.** Nhãn cạnh: số ở cửa sổ nền / '
        'sự cố; dòng dưới: số span lỗi (status ERROR) nền/sự cố và p95 thời lượng (ms). '
        'Dịch vụ → dịch vụ: quan hệ span cha–con khác service (đếm span con). Dịch vụ → DB/cache: **span DB phía client** '
        '(không gọi là request); đích là DB theo `db.name`, gộp về instance khi `db.name` không là thực thể của ca '
        '(vd. MongoDB `user_db`). RabbitMQ: span PRODUCER dịch vụ → broker (exchange, routing key), span CONSUMER '
        'broker → dịch vụ (queue); ca không có span RabbitMQ ghi ở tiêu đề nút broker. Bảng dưới đồ thị liệt kê đủ số; '
        'bấm nút dịch vụ để mở lớp thao tác.')


def git_json(path):
    raw = subprocess.check_output(['git', '-C', str(REPO), 'show', f'{BASE_COMMIT}:{path}'])
    return json.loads(raw.decode('utf-8')), hashlib.sha256(raw).hexdigest()


def infinity(ref, url, root, cols):
    return {'refId': ref, 'datasource': INF, 'type': 'json', 'source': 'url', 'parser': 'backend', 'format': 'table',
            'url': url, 'url_options': {'method': 'GET', 'data': ''}, 'root_selector': root,
            'columns': [{'selector': c, 'text': c, 'type': t} for c, t in cols]}


def walk(panels):
    for p in panels:
        yield p
        yield from walk(p.get('panels', []))


NEW_NOTE = ('**Hai phương pháp chạy trên cùng một cảnh báo.** V082 (bản trước) lấy nền sát cảnh báo và chỉ nêu tên thành phần. '
            '**Phương pháp mới** ước lượng lúc lỗi bắt đầu (t₀), lấy 5 phút trước t₀ làm nền, tách từng yêu cầu thành '
            '“chờ bên khác” và “tự xử lý”, nên chỉ ra được cả **cạnh** (A → B: chậm khi A chờ B). '
            'Nơi hạng 1 chưa đủ bằng chứng thì ghi rõ “bằng chứng chưa đủ”. Phương pháp mới chạy sau V082 khoảng 1–2 phút. Giờ trong các bảng này là giờ Việt Nam.')


SHORT = {  # lời giải thích đầy đủ nằm trong file kết quả; bảng chỉ hiện câu ngắn cho vừa cột
    'Đa số yêu cầu chậm là do chờ ở đây; bỏ phần chờ thì phần còn lại bình thường, hoặc pool kết nối xác nhận':
        'Chậm do chờ ở đây; phần còn lại bình thường hoặc pool xác nhận',
    'Bên gọi thấy chậm nhưng bên được gọi xử lý bình thường': 'Bên gọi thấy chậm, bên được gọi vẫn xử lý bình thường',
    'Lệnh tới bên này chậm và bên gọi chậm vì chờ nó': 'Lệnh tới đây chậm, bên gọi phải chờ',
}


def new_method():
    """T-087: bốn bảng của phương pháp mới, đọc paired-d-001/<ca>.json do rca/online/paired_d_watcher.py ghi. Không đổi bảng V082."""
    url = 'http://localhost:3000/public/rca/paired-d-001/${ca}.json'  # bộ riêng, không nằm trong bộ của V082

    def table(pid, title, root, cols, x, y, w, h, widths=()):
        over = [{'matcher': {'id': 'byName', 'options': name}, 'properties': [{'id': 'custom.width', 'value': px}]}
                for name, px in widths]
        return {'id': pid, 'type': 'table', 'title': title, 'gridPos': {'x': x, 'y': y, 'w': w, 'h': h}, 'datasource': INF,
                'targets': [infinity('a', url, root, [(c, t) for c, _, t in cols])],
                'fieldConfig': {'defaults': {'noValue': '—', 'custom': {'cellOptions': {'type': 'auto', 'wrapText': True}},
                                             'mappings': [{'type': 'value', 'options': {
                                                 k: {'text': v, 'index': i} for i, (k, v) in enumerate(SHORT.items())}}]},
                                'overrides': over},
                'transformations': [{'id': 'organize', 'options': {'indexByName': {c: i for i, (c, _, _) in enumerate(cols)},
                                                                   'renameByName': {c: n for c, n, _ in cols}}}],
                'options': {'showHeader': True, 'cellHeight': 'sm', 'footer': {'show': False}}}
    s, n = 'string', 'number'
    return [
        {'id': 50, 'type': 'text', 'title': 'Đọc phần này', 'gridPos': {'x': 0, 'y': 13, 'w': 24, 'h': 4},
         'options': {'mode': 'markdown', 'content': NEW_NOTE}},
        table(51, 'Kết luận nguyên nhân gốc — ca ${ca}', 'so_sanh',
              [('cach', 'Phương pháp', s), ('nguyen_nhan', 'Nguyên nhân (hạng 1)', s), ('ghi_chu', 'Cách chọn nền, hạng sau', s)],
              0, 17, 13, 9, [('Phương pháp', 140), ('Nguyên nhân (hạng 1)', 230)]),
        table(52, 'Phương pháp mới — mốc thời gian đã dùng', 'nen', [('muc', 'Mục', s), ('gia_tri', 'Giá trị', s)],
              13, 17, 11, 9, [('Mục', 215)]),
        table(53, 'Phương pháp mới — vì sao chọn vị trí này (nền, sau: trung vị)', 'bang_chung',
              [('hang', 'Hạng', n), ('vi_tri', 'Vị trí', s), ('dau_hieu', 'Dấu hiệu', s), ('chi_tiet', 'Thao tác', s),
               ('truoc', 'Nền', s), ('sau', 'Sau', s), ('nguong', 'Ngưỡng', s),
               ('vuot', 'Vượt ngưỡng', s), ('vi_sao', 'Vì sao', s), ('diem', 'Điểm', n)],
              0, 26, 24, 10, [('Hạng', 55), ('Vị trí', 195), ('Dấu hiệu', 140), ('Nền', 85), ('Sau', 85), ('Ngưỡng', 85),
                              ('Vượt ngưỡng', 110), ('Điểm', 65)]),
        table(54, 'Phương pháp mới — nơi chỉ bị kéo chậm theo, không tính là nguyên nhân (nền, sau: trung vị)', 'lan_truyen',
              [('noi', 'Nơi thấy chậm', s), ('dau_hieu', 'Dấu hiệu', s), ('chi_tiet', 'Thao tác', s),
               ('truoc', 'Nền', s), ('sau', 'Sau', s), ('vuot', 'Vượt ngưỡng', s), ('do', 'Chậm vì chờ', s),
               ('diem', 'Điểm', n)],
              0, 36, 24, 9, [('Nơi thấy chậm', 160), ('Nền', 85), ('Sau', 85), ('Vượt ngưỡng', 110), ('Chậm vì chờ', 170), ('Điểm', 65)]),
    ]


GIO_VN = '"[Y0001]-[M01]-[D01] [H01]:[m01]","+0700"'


def case_list(p):
    """Bảng danh sách ca: ca mới lên đầu, tu/den hiện giờ Việt Nam; link mở ca dùng mốc gốc ở hai cột ẩn."""
    t = p['targets'][0]
    for cu, moi in (('su_co.{', 'su_co^(>tu).{'),
                    ('"tu":$fromMillis(tu),"den":$fromMillis(den)',
                     f'"tu":$fromMillis(tu,{GIO_VN}),"den":$fromMillis(den,{GIO_VN}),'
                     '"tu_goc":$fromMillis(tu),"den_goc":$fromMillis(den)')):
        assert t['root_selector'].count(cu) == 1
        t['root_selector'] = t['root_selector'].replace(cu, moi)
    link = p['fieldConfig']['overrides'][0]['properties'][0]['value'][0]
    for c in ('tu', 'den'):
        assert link['url'].count('${__data.fields.%s}' % c) == 1
        link['url'] = link['url'].replace('${__data.fields.%s}' % c, '${__data.fields.%s_goc}' % c)
        t['columns'].append({'selector': c + '_goc', 'text': c + '_goc', 'type': 'string'})
        p['fieldConfig']['overrides'].append({'matcher': {'id': 'byName', 'options': c + '_goc'},
                                              'properties': [{'id': 'custom.hidden', 'value': True}]})
    return p


def fix_panels(d):
    """Trang sự cố: danh sách ca, giờ Việt Nam ở bảng "Bản, hash…", link bằng chứng bị mã hóa hai lần."""
    done = set()
    for p in walk(d['panels']):
        if p['id'] == 2:
            case_list(p)
        elif p['id'] == 3:
            t = p['targets'][0]
            for i, cu in enumerate(('"b_gia_tri":tu_utc', '"b_gia_tri":den_loai_tru')):
                assert t['root_selector'].count(cu) == 1
                t['root_selector'] = t['root_selector'].replace(
                    cu, f'"b_gia_tri":$fromMillis(cua_so_ms[{i}],"[Y0001]-[M01]-[D01] [H01]:[m01]:[s01]","+0700") & " (giờ Việt Nam)"')
        elif p['id'] in (10, 29):  # ${__value.raw} bị Grafana mã hóa thêm một lần (%7B → %257B) nên Explore mở trang trống
            link = p['fieldConfig']['overrides'][0]['properties'][0]['value'][0]
            assert link['url'] == '${__value.raw}'
            link['url'] = '${__data.fields.url:raw}'
        else:
            continue
        done.add(p['id'])
    assert done == {2, 3, 10, 29}, done


def incidents(base):
    d = copy.deepcopy(base)
    d.update(id=None, version=1, title='RCA — sự cố (phương pháp mới, V082, V071, P7)',
             tags=['RCA', 'T-068', 'su-co'], timezone='Asia/Ho_Chi_Minh', editable=False)
    shift = 42  # 41 (h5) + 40 (h22) + 42 (h10) + 43 (h5)
    for p in walk(d['panels']):
        if p['gridPos']['y'] >= 45:
            p['gridPos']['y'] += shift
    graph_url = 'http://localhost:3000/public/rca/paired-d-001/do-thi/${ban}/${ca}.json'  # paired_d_watcher.py dựng
    node_cols = [('id', 'string'), ('title', 'string'), ('mainstat', 'string'), ('secondarystat', 'string'),
                 ('color', 'string'), ('detail__lop', 'string'), ('detail__hang', 'number'),
                 ('detail__span_N', 'number'), ('detail__span_A', 'number'), ('detail__loi_N', 'number'),
                 ('detail__loi_A', 'number'), ('detail__url', 'string')]
    edge_cols = [('id', 'string'), ('source', 'string'), ('target', 'string'), ('mainstat', 'string'),
                 ('secondarystat', 'string'), ('detail__loai', 'string'), ('detail__don_vi', 'string'),
                 ('detail__so_N', 'number'), ('detail__so_A', 'number'), ('detail__loi_N', 'number'),
                 ('detail__loi_A', 'number'), ('detail__p50_N_ms', 'number'), ('detail__p50_A_ms', 'number'),
                 ('detail__p95_N_ms', 'number'), ('detail__p95_A_ms', 'number'), ('detail__chi_tiet', 'string'),
                 ('detail__can_cu', 'string'), ('color', 'string'), ('thickness', 'number')]
    table_cols = [('source', 'string'), ('target', 'string'), ('detail__loai', 'string'), ('detail__don_vi', 'string'), ('detail__so_N', 'number'),
                  ('detail__so_A', 'number'), ('detail__loi_N', 'number'), ('detail__loi_A', 'number'),
                  ('detail__p50_N_ms', 'number'), ('detail__p50_A_ms', 'number'), ('detail__p95_N_ms', 'number'),
                  ('detail__p95_A_ms', 'number'), ('detail__chi_tiet', 'string')]
    table_names = {'source': 'Nguồn', 'target': 'Đích', 'detail__don_vi': 'Đơn vị', 'detail__so_N': 'Nền',
                   'detail__so_A': 'Sự cố', 'detail__loi_N': 'Lỗi nền', 'detail__loi_A': 'Lỗi sự cố',
                   'detail__p50_N_ms': 'p50 nền (ms)', 'detail__p50_A_ms': 'p50 sự cố (ms)',
                   'detail__p95_N_ms': 'p95 nền (ms)', 'detail__p95_A_ms': 'p95 sự cố (ms)',
                   'detail__chi_tiet': 'Chi tiết (DB, exchange/routing key, queue)'}
    note_cols = [('muc', 'string'), ('so', 'number'), ('chi_tiet', 'string')]
    d['panels'] += [
        {'id': 41, 'type': 'text', 'title': 'Chú giải đồ thị dịch vụ', 'gridPos': {'x': 0, 'y': 45, 'w': 24, 'h': 5},
         'options': {'mode': 'markdown', 'content': NOTE}},
        {'id': 40, 'type': 'nodeGraph', 'title': 'Đồ thị dịch vụ — ca ${ca} — ${theo}',
         'description': NOTE.replace('**', ''), 'gridPos': {'x': 0, 'y': 50, 'w': 24, 'h': 22}, 'datasource': INF,
         'targets': [infinity('nodes', graph_url, 'nut', node_cols), infinity('edges', graph_url, 'canh', edge_cols)],
         # T-068 R1: link chỉ gắn vào trường detail__url của nút (file đồ thị dựng sẵn đường dẫn đúng bản, ca,
         # cửa sổ); khung cạnh không có trường này nên cạnh không có link; nút chú thích mở bảng trạng thái.
         'fieldConfig': {'defaults': {}, 'overrides': [{'matcher': {'id': 'byName', 'options': 'detail__url'},
                                                        'properties': [{'id': 'links', 'value': [
             {'title': 'Mở chi tiết (lớp thao tác, hoặc bảng trạng thái nếu không có đầu ra)',
              'url': '${__data.fields.detail__url}'}]}]}]},
         'options': {'nodes': {}, 'edges': {}}},
        {'id': 42, 'type': 'table', 'title': 'Số liệu cạnh đồ thị dịch vụ — quan sát trace, không phải đầu ra phương pháp',
         'gridPos': {'x': 0, 'y': 72, 'w': 24, 'h': 10}, 'datasource': INF,
         'targets': [infinity('canh', graph_url, 'canh', table_cols)],
         'fieldConfig': {'defaults': {'noValue': '—'}, 'overrides': []},
         'transformations': [{'id': 'filterByValue', 'options': {'type': 'exclude', 'match': 'any', 'filters': [
             {'fieldName': 'detail__loai', 'config': {'id': 'equal', 'options': {'value': 'chu_thich'}}}]}},
                             {'id': 'organize', 'options': {'excludeByName': {'detail__loai': True},
                                                            'indexByName': {c: i for i, (c, _) in enumerate(table_cols)},
                                                            'renameByName': table_names}}],
         'options': {'showHeader': True, 'cellHeight': 'sm', 'footer': {'show': False}}},
        {'id': 43, 'type': 'table', 'title': 'Ghi chú đồ thị — phần không vẽ, gộp, thiếu RabbitMQ',
         'gridPos': {'x': 0, 'y': 82, 'w': 24, 'h': 5}, 'datasource': INF,
         'targets': [infinity('ghi_chu', graph_url, 'ghi_chu', note_cols)],
         'fieldConfig': {'defaults': {'noValue': '—'}, 'overrides': []},
         'transformations': [{'id': 'organize', 'options': {'indexByName': {'muc': 0, 'so': 1, 'chi_tiet': 2},
                                                             'renameByName': {'muc': 'Mục', 'so': 'Số span',
                                                                              'chi_tiet': 'Chi tiết'}}}],
         'options': {'showHeader': True, 'cellHeight': 'sm', 'footer': {'show': False}}},
    ]
    for p in walk(d['panels']):  # T-087: chèn phần phương pháp mới ngay dưới danh sách ca, đẩy phần cũ xuống 32 hàng
        if p['gridPos']['y'] >= 13:
            p['gridPos']['y'] += 32
        if p['id'] == 1:
            cu = 'V082 là bản đề xuất cuối'
            assert p['options']['content'].count(cu) == 1
            p['options']['content'] = p['options']['content'].replace(cu, 'V082 là bản trước phương pháp mới (hai bên đặt cạnh nhau ở dưới)')
    fix_panels(d)
    v = copy.deepcopy(next(v for v in d['templating']['list'] if v['name'] == 't_tu'))  # chữ "tô theo …" ở tiêu đề đồ thị
    v.update(name='theo', label='theo', skipUrlSync=True)  # chữ cũ trên URL không đè chữ của ca đang mở
    v['query']['infinityQuery'].update(url=graph_url, root_selector='$$.([{"v":theo}])')
    d['templating']['list'].append(v)
    d['panels'] += new_method()
    d['panels'].sort(key=lambda p: (p['gridPos']['y'], p['gridPos']['x']))
    return d


def replay(base):
    d = copy.deepcopy(base)
    d.update(id=None, version=1, title='RCA — phát lại có đáp án', tags=['RCA', 'T-068', 'phat-lai'], editable=False)
    return d


def start(base_uid):
    d = {'uid': base_uid, 'id': None, 'version': 1, 'title': 'Bắt đầu tại đây — mục lục RCA FlashTicket',
         'tags': ['RCA', 'T-068', 'muc-luc'], 'timezone': 'Asia/Ho_Chi_Minh', 'editable': False, 'schemaVersion': 42,
         'time': {'from': 'now-1h', 'to': 'now'}, 'templating': {'list': []}}
    text = ('## Bắt đầu tại đây\n\n'
            '- **[Hệ thống FlashTicket](/d/flashticket-he-thong)** — lưu lượng, độ trễ p90, lỗi 5xx theo service; '
            'bộ nhớ JVM; bản đồ dịch vụ trực tiếp; log ứng dụng. Mặc định 1 giờ gần nhất.\n'
            '- **[RCA — sự cố](/d/t065-l8b-rca)** — đầu trang là kết luận của phương pháp mới cạnh V082; chọn bản (V082, V071 thay thế có xếp hạng cạnh, '
            'P7 khóa) → ca → đồ thị dịch vụ → service → thao tác → bằng chứng. Mở ca từ bảng dưới đây để có '
            'đúng cửa sổ thời gian.\n'
            '- **[RCA — phát lại có đáp án](/d/t065-l8b-phat-lai)** — lớp đáp án tách riêng; trang sự cố và '
            'mục lục không chứa đáp án.\n\n'
            'Nguồn dữ liệu RCA: chỉ mục bản 3 `t065-l11-001`. Cửa sổ ca: [t−300 s, t+300 s). '
            'Đồ thị dịch vụ chỉ để hiển thị; cạnh là quan sát trace, không phải đầu ra phương pháp. '
            'Dashboard lưu trữ của các lượt thử không còn hiện trên giao diện (repo lab, `observability/grafana/README.md`).')
    cols = [('ma', 'string'), ('nguon', 'string'), ('trang_thai_chay', 'string'), ('ket_luan', 'string'),
            ('tu', 'string'), ('den', 'string')]
    d['panels'] = [
        {'id': 1, 'type': 'text', 'title': 'Mục lục', 'gridPos': {'x': 0, 'y': 0, 'w': 24, 'h': 9},
         'options': {'mode': 'markdown', 'content': text}},
        {'id': 2, 'type': 'table', 'title': 'Ca của bản V082 — bấm mã ca để mở đúng cửa sổ',
         'gridPos': {'x': 0, 'y': 9, 'w': 24, 'h': 16}, 'datasource': INF,
         'targets': [infinity('list', f'{DATA}/du-lieu/{V082}/chi-muc.json',
                              '$$.([su_co.{"ma":ma,"nguon":nguon,"trang_thai_chay":trang_thai_chay,"ket_luan":ket_luan,'
                              '"tu":$fromMillis(tu),"den":$fromMillis(den)}])', cols)],
         'fieldConfig': {'defaults': {'custom': {'cellOptions': {'type': 'auto'}}, 'noValue': '—'},
                         'overrides': [{'matcher': {'id': 'byName', 'options': 'ma'}, 'properties': [
                             {'id': 'links', 'value': [{'title': 'Mở ca', 'url': '/d/t065-l8b-rca?var-ban=V082-V066%2BH8a'
                                                        '&var-ca=${__data.fields.ma}&var-op=&from=${__data.fields.tu}'
                                                        '&to=${__data.fields.den}'}]}]}]},
         'transformations': [{'id': 'organize', 'options': {'indexByName': {c: i for i, (c, _) in enumerate(cols)}}}],
         'options': {'showHeader': True, 'cellHeight': 'sm', 'footer': {'show': False}}},
    ]
    case_list(d['panels'][1])
    return d


def ts(pid, title, expr, x, y, unit=None, w=12, legend='{{service_name}}'):
    p = {'id': pid, 'type': 'timeseries', 'title': title, 'gridPos': {'x': x, 'y': y, 'w': w, 'h': 8},
         'datasource': PROM, 'targets': [{'refId': 'A', 'expr': expr, 'legendFormat': legend}],
         'fieldConfig': {'defaults': {}, 'overrides': []}}
    if unit:
        p['fieldConfig']['defaults']['unit'] = unit
    return p


def system():
    svc = 'api-gateway|booking-service|event-service|payment-service|ticket-service|user-service|keycloak|discovery-server'
    panels = [
        {'id': 1, 'type': 'text', 'title': 'Đọc trang này', 'gridPos': {'x': 0, 'y': 0, 'w': 24, 'h': 3},
         'options': {'mode': 'markdown', 'content':
                     'Số đo trực tiếp của FlashTicket theo service, từ metric HTTP của ứng dụng (OpenTelemetry). '
                     'Lượng gọi = request/giây; độ trễ = p90; lỗi = response 5xx/giây (0 khi không có lỗi). '
                     'Bản đồ dịch vụ dựng từ metric service graph do Collector tính từ trace. '
                     'Trang này không chạy RCA; kết quả RCA ở [RCA — sự cố](/d/t065-l8b-rca).'}},
        ts(2, 'Lượng gọi — request/giây theo service',
           'sum by(service_name) (rate(http_server_request_duration_seconds_count[1m]))', 0, 3, 'reqps'),
        ts(3, 'Độ trễ p90 theo service',
           'histogram_quantile(0.9, sum by(le,service_name) (rate(http_server_request_duration_seconds_bucket[1m])))',
           12, 3, 's'),
        ts(4, 'Lỗi — response 5xx/giây theo service',
           'sum by(service_name) (rate(http_server_request_duration_seconds_count{http_response_status_code=~"5.."}[1m])) '
           'or on(service_name) (0 * sum by(service_name) (rate(http_server_request_duration_seconds_count[1m])))',
           0, 11, 'reqps'),
        ts(5, 'Bộ nhớ JVM đã dùng theo service', 'sum by(service_name) (jvm_memory_used_bytes)', 12, 11, 'bytes'),
        {'id': 6, 'type': 'nodeGraph', 'title': 'Bản đồ dịch vụ trực tiếp (Tempo service graph)',
         'gridPos': {'x': 0, 'y': 19, 'w': 24, 'h': 16}, 'datasource': {'type': 'tempo', 'uid': 'tempo'},
         'targets': [{'refId': 'A', 'datasource': {'type': 'tempo', 'uid': 'tempo'}, 'queryType': 'serviceMap'}],
         'options': {'nodes': {}, 'edges': {}}},
        {'id': 7, 'type': 'logs', 'title': 'Log ứng dụng', 'gridPos': {'x': 0, 'y': 35, 'w': 24, 'h': 10},
         'datasource': {'type': 'loki', 'uid': 'loki'},
         'targets': [{'refId': 'A', 'expr': '{service_name=~"' + svc + '"}', 'queryType': 'range'}],
         'options': {'showTime': True, 'wrapLogMessage': True, 'sortOrder': 'Descending'}},
    ]
    return {'uid': 'flashticket-he-thong', 'id': None, 'version': 1, 'title': 'Hệ thống FlashTicket — lưu lượng, độ trễ, lỗi',
            'tags': ['FlashTicket', 'T-068', 'he-thong'], 'timezone': 'Asia/Ho_Chi_Minh', 'editable': False, 'schemaVersion': 42,
            'refresh': '30s', 'time': {'from': 'now-1h', 'to': 'now'}, 'templating': {'list': []}, 'panels': panels}


def write(rel, obj):
    p = DASH / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    txt = json.dumps(obj, ensure_ascii=False, indent=1) + '\n'
    if BO != BO_GOC:  # đổi nguồn hiển thị sang bộ BO
        txt = txt.replace('public/rca/' + BO_GOC, 'public/rca/' + BO).replace('`' + BO_GOC + '`', '`' + BO + '`')
        if BO_GOC in txt:
            raise SystemExit(f'{rel}: còn chuỗi {BO_GOC} sau khi đổi nguồn; dừng')
    p.write_bytes(txt.encode('utf-8'))  # LF trên mọi máy
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    rca, h_rca = git_json('observability/grafana/dashboards/10-current-results/t065-l8b-rca.json')
    rep, h_rep = git_json('observability/grafana/dashboards/10-current-results/t065-l8b-phat-lai.json')
    idx, h_idx = git_json('observability/grafana/dashboards/00-start-here/t065-l5-muc-luc.json')
    out = {'base_commit': BASE_COMMIT, 'base_sha256': {'t065-l8b-rca': h_rca, 't065-l8b-phat-lai': h_rep,
                                                       't065-l5-muc-luc': h_idx}, 'out_sha256': {}}
    out['out_sha256']['00-start-here/start.json'] = write('00-start-here/start.json', start(idx['uid']))
    out['out_sha256']['10-system/flashticket-he-thong.json'] = write('10-system/flashticket-he-thong.json', system())
    out['out_sha256']['20-incidents/rca-incidents.json'] = write('20-incidents/rca-incidents.json', incidents(rca))
    out['out_sha256']['30-replay/rca-replay.json'] = write('30-replay/rca-replay.json', replay(rep))
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
