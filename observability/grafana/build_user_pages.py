#!/usr/bin/env python3
"""T-087 (24/12): ba trang gọn cho người dùng: danh sách sự cố → kết quả chẩn đoán → đồ thị phụ thuộc. Chạy trên laptop.

    py -3 -B observability/grafana/build_user_pages.py

    dashboards/10-system/su-co-danh-sach.json   "Danh sách sự cố"
    dashboards/10-system/su-co-ket-qua.json     "Kết quả chẩn đoán"
    dashboards/10-system/su-co-do-thi.json      "Đồ thị phụ thuộc"

Thêm bên cạnh các trang của build_dashboards.py, không thay trang nào. Đặt ở 10-system để Grafana tự nạp, không phải restart.
Chỉ đọc file do rca/online/paired_d_watcher.py ghi (paired-d-001/), đổi tên và đơn vị lúc hiển thị; không đổi số, hạng, kết luận.
"""
import json
import os
import pathlib
import re

HERE = pathlib.Path(__file__).resolve().parent
DASH = HERE / 'dashboards'
INF = {'type': 'yesoreyeram-infinity-datasource', 'uid': 'infinity-rca'}
BO = os.environ.get('RCA_G1_BO', 'online-demo-001')  # bộ có chi-muc.json (danh sách ca)
if not re.fullmatch(r'dev|online-[a-z0-9-]+', BO):
    raise SystemExit('RCA_G1_BO phải là dev hoặc online-…')
GOC = 'http://localhost:3000/public/rca/'
CHI_MUC = f'{GOC}{BO}/du-lieu/V082-V066+H8a/chi-muc.json'
KET_QUA = GOC + 'paired-d-001/${ca}.json'
DO_THI = GOC + 'paired-d-001/do-thi/V082-V066+H8a/${ca}.json'
CA_DAU = 1797865690  # ca đầu tiên có kết quả của phương pháp; ca trước đó không hiện
DS_UID, KQ_UID, DT_UID = 'su-co-danh-sach', 'su-co-ket-qua', 'su-co-do-thi'
DO, CAM = '#E02F44', '#FF9830'

TEN = {'api-gateway': 'Cổng API', 'booking-service': 'Dịch vụ đặt vé', 'event-service': 'Dịch vụ sự kiện',
       'payment-service': 'Dịch vụ thanh toán', 'ticket-service': 'Dịch vụ phát hành vé', 'user-service': 'Dịch vụ người dùng',
       'booking_db': 'CSDL đặt vé', 'event_db': 'CSDL sự kiện', 'payment_db': 'CSDL thanh toán', 'ticket_db': 'CSDL phát hành vé',
       'mongodb-instance': 'CSDL người dùng', 'postgresql-shared-instance': 'Máy chủ CSDL', 'cache': 'Bộ nhớ đệm',
       'broker': 'Hàng đợi tin nhắn', 'config-discovery': 'Cấu hình dịch vụ', 'keycloak': 'Đăng nhập', 'keycloak_db': 'CSDL đăng nhập'}
DAU_HIEU = {'Thời gian đợi lấy kết nối DB': 'Thời gian đợi kết nối cơ sở dữ liệu',
            'Thời gian giữ kết nối DB': 'Thời gian giữ kết nối cơ sở dữ liệu',
            'Tỷ lệ pool kết nối đang dùng': 'Tỷ lệ kết nối đang dùng',
            'Yêu cầu đang đợi kết nối': 'Số yêu cầu đang đợi kết nối',
            'Lượt hết hạn đợi kết nối': 'Số lượt đợi kết nối quá hạn',
            'Thời gian cả yêu cầu': 'Thời gian xử lý một yêu cầu',
            'Thời gian chờ bên được gọi': 'Thời gian chờ bên được gọi trả lời',
            'Không đáp kiểm tra sống': 'Dịch vụ không trả lời',
            'CPU dùng (nhân)': 'CPU đang dùng (nhân)'}

# JSONata dùng chung: $n đổi tên vị trí (cả cạnh "A → B"), $g đổi số đo ra chữ có đơn vị, $b là bảng xếp hạng
CHUNG = ('$ten := ' + json.dumps(TEN, ensure_ascii=False) + ';'
         '$dh := ' + json.dumps(DAU_HIEU, ensure_ascii=False) + ';'
         '$m := function($x){$lookup($ten,$x) ? $lookup($ten,$x) : $x};'
         '$n := function($v){$contains($v," → ") ? $m($substringBefore($v," → ")) & " → " & $m($substringAfter($v," → ")) : $m($v)};'
         '$d := function($x){$lookup($dh,$x) ? $lookup($dh,$x) : $substringBefore($x," (kênh V082)")};'
         '$g := function($l,$x){$x="" or $x="—" ? "—" : $replace('
         '$l="Thời gian đợi lấy kết nối DB" or $l="Thời gian giữ kết nối DB" ? '
         '($number($x)>=1000 ? $string($round($number($x)/1000,1)) & " giây" : $string($round($number($x),1)) & " ms") : '
         '$l="Tỷ lệ pool kết nối đang dùng" ? $string($round($number($x)*100,0)) & "%" : '
         '$contains($x," ") ? $string($round($number($substringBefore($x," ")),1)) & " " & $substringAfter($x," ") : $x, ".", ",")};')
BANG = ('$b := $exists($r.bang_xep_hang) ? $r.bang_xep_hang : $r.xep_hang.{"hang":rank,"tang":1,"vi_tri":[location]};')
GIO = '"[H01]:[m01]:[s01]","+0700"'


def infinity(ref, url, root, cols):
    return {'refId': ref, 'datasource': INF, 'type': 'json', 'source': 'url', 'parser': 'backend', 'format': 'table',
            'url': url, 'url_options': {'method': 'GET', 'data': ''}, 'root_selector': root,
            'columns': [{'selector': c, 'text': c, 'type': t} for c, t in cols]}


def table(pid, title, url, root, cols, y, h, over=()):
    """cols: (trường, tên cột, độ rộng hoặc None)."""
    return {'id': pid, 'type': 'table', 'title': title, 'gridPos': {'x': 0, 'y': y, 'w': 24, 'h': h}, 'datasource': INF,
            'targets': [infinity('a', url, root, [(c, 'string') for c, _, _ in cols])],
            'fieldConfig': {'defaults': {'noValue': '—', 'custom': {'filterable': False, 'cellOptions': {'type': 'auto', 'wrapText': True}}},
                            'overrides': [{'matcher': {'id': 'byName', 'options': ten}, 'properties': [
                                {'id': 'custom.width', 'value': px}]} for _, ten, px in cols if px] + list(over)},
            'transformations': [{'id': 'organize', 'options': {'indexByName': {c: i for i, (c, _, _) in enumerate(cols)},
                                                               'renameByName': {c: ten for c, ten, _ in cols}}}],
            'options': {'showHeader': True, 'cellHeight': 'lg', 'footer': {'show': False}}}


def page(uid, title, panels, **k):
    return {'uid': uid, 'id': None, 'version': 1, 'title': title, 'tags': ['FlashTicket'], 'timezone': 'Asia/Ho_Chi_Minh',
            'editable': False, 'schemaVersion': 42, 'refresh': '', 'timepicker': {'hidden': True},
            'time': {'from': 'now-1h', 'to': 'now'}, 'templating': {'list': []}, 'links': [], 'panels': panels, **k}


def incidents():
    root = ('$$.([su_co[t_hat>=%d]^(>t_hat).{"luc":$fromMillis(t_hat*1000,"[H01]:[m01]:[s01] ngày [D01]/[M01]/[Y0001]","+0700"),'
            '"ma":ma,"xem":"Xem kết quả chẩn đoán"}])' % CA_DAU)
    link = {'title': 'Xem kết quả chẩn đoán', 'url': f'/d/{KQ_UID}?var-ca=${{__data.fields["Mã sự cố"]}}'}
    return page(DS_UID, 'Danh sách sự cố', [
        table(1, 'Sự cố hệ thống đã tự phát hiện, mới nhất ở trên', CHI_MUC, root,
              [('luc', 'Thời điểm cảnh báo', None), ('ma', 'Mã sự cố', None), ('xem', 'Kết quả', None)], 0, 20,
              [{'matcher': {'id': 'byName', 'options': 'Kết quả'}, 'properties': [{'id': 'links', 'value': [link]}]}])],
        refresh='30s')


def chung(*trang):
    """Ô chọn sự cố và nút chuyển trang, giống nhau ở trang kết quả và trang đồ thị."""
    chon = {'refId': 'v', 'datasource': INF, 'type': 'json', 'source': 'url', 'parser': 'backend', 'format': 'table', 'url': CHI_MUC,
            'url_options': {'method': 'GET', 'data': ''},
            'root_selector': '$$.([su_co[t_hat>=%d]^(>t_hat).{"__text":$fromMillis(t_hat*1000,"[H01]:[m01] [D01]/[M01]","+0700") '
                             '& " · " & ma,"__value":ma}])' % CA_DAU,
            'columns': [{'selector': c, 'text': c, 'type': 'string'} for c in ('__text', '__value')]}
    ca = {'name': 'ca', 'label': 'Sự cố', 'type': 'query', 'datasource': INF, 'refresh': 1, 'hide': 0, 'includeAll': False,
          'multi': False, 'current': {}, 'options': [],
          'query': {'queryType': 'infinity', 'infinityQuery': chon, 'query': '', 'refId': 'variable'}}
    return dict(templating={'list': [ca]}, links=[
        {'type': 'link', 'title': ten, 'url': f'/d/{uid}', 'icon': 'dashboard', 'targetBlank': False, 'asDropdown': False,
         'includeVars': uid != DS_UID, 'keepTime': False, 'tags': [], 'tooltip': ''} for uid, ten in trang])


def result():
    def stat(pid, title, x, w, bieu_thuc, mau):
        return {'id': pid, 'type': 'stat', 'title': title, 'gridPos': {'x': x, 'y': 0, 'w': w, 'h': 4}, 'datasource': INF,
                'targets': [infinity('a', KET_QUA, f'$$.($r := $;{CHUNG}{BANG}[{{"v":{bieu_thuc}}}])', [('v', 'string')])],
                'fieldConfig': {'defaults': {'noValue': '—', 'color': {'mode': 'fixed', 'fixedColor': mau}}, 'overrides': []},
                'options': {'reduceOptions': {'values': True, 'calcs': [], 'fields': '/.*/'}, 'textMode': 'value',
                            'colorMode': 'value', 'graphMode': 'none', 'justifyMode': 'auto', 'text': {'valueSize': 34}}}
    goc = ('$r.trang_thai!="xong" ? $r.so_sanh[-1].nguyen_nhan : ($h := $b[hang=1 and tang<=2];'
           '$count($h)=0 ? "Chưa tìm thấy vị trí bất thường" : '
           '$join([$h.vi_tri.$n($)],", ") & ($h[0].tang=2 ? " (bằng chứng chưa đủ)" : ""))')
    hang = ('$$.($r := $;' + CHUNG + BANG +
            '$r.trang_thai!="xong" ? [{"hang":"—","vi_tri":$r.so_sanh[-1].nguyen_nhan}] : '
            '[$b[tang<=3 and hang<=5].($h := $; $v := vi_tri[0];'
            '$l := $r.lan_truyen[noi=$v]; $e := $h.hang=1 or $count($l)=0 ? $r.bang_chung[vi_tri=$v][0] : $l[truoc!="—"][0];'
            '{"hang":$string(hang),"vi_tri":$join([vi_tri.$n($)],", "),'
            '"nhan_dinh": hang=1 ? (tang=1 ? "Nghi là nguyên nhân gốc" : "Nghi ngờ nhất, bằng chứng chưa đủ") : '
            '$count($l)>0 or tang=3 ? "Chậm theo" & ($exists($e.do) and $e.do!="—" ? ", vì chờ " & $n($e.do) : "") : '
            'tang=1 ? "Cũng có bằng chứng" : "Có bất thường, chưa đủ bằng chứng",'
            '"dau_hieu":$exists($e) ? $d($e.dau_hieu) : "—",'
            '"truoc":$exists($e) ? $g($e.dau_hieu,$e.truoc) : "—","sau":$exists($e) ? $g($e.dau_hieu,$e.sau) : "—"})])')
    mau = {'matcher': {'id': 'byName', 'options': 'Nhận định'}, 'properties': [
        {'id': 'custom.cellOptions', 'value': {'type': 'color-text', 'wrapText': True}},
        {'id': 'color', 'value': {'mode': 'fixed', 'fixedColor': 'text'}},
        {'id': 'mappings', 'value': [{'type': 'regex', 'options': {'pattern': f'^({chu}.*)$', 'result': {'text': '$1', 'color': m, 'index': i}}}
                                     for i, (chu, m) in enumerate([('Nghi', DO), ('Chậm theo', CAM)])]}]}
    return page(KQ_UID, 'Kết quả chẩn đoán', [
        stat(1, 'Nguyên nhân gốc', 0, 12, goc, DO),
        stat(2, 'Lỗi bắt đầu lúc (ước lượng)', 12, 6, f'$type($r.t0)="number" ? $fromMillis($r.t0*1000,{GIO}) : "Chưa rõ"', 'text'),
        stat(3, 'Hệ thống phát cảnh báo lúc', 18, 6, f'$type($r.t)="number" ? $fromMillis($r.t*1000,{GIO}) : "Chưa rõ"', 'text'),
        table(4, 'Xếp hạng các vị trí nghi ngờ', KET_QUA, hang,
              [('hang', 'Hạng', 80), ('vi_tri', 'Vị trí', 290), ('nhan_dinh', 'Nhận định', 330), ('dau_hieu', 'Dấu hiệu chính', None),
               ('truoc', 'Bình thường', 140), ('sau', 'Khi có lỗi', 140)], 4, 10, [mau])],
        **chung((DS_UID, 'Danh sách sự cố'), (DT_UID, 'Xem đồ thị phụ thuộc')))


def graph():
    # mainstat là "#hạng", rỗng khi bình thường. Giữ cạnh có ít nhất một đầu bất thường; bỏ dịch vụ cấu hình (nơi nào cũng gọi) khi nó bình thường.
    loc = ('$la := nut[mainstat!=""].id; $c := canh[(source in $la or target in $la) and '
           '(("config-discovery" in $la) or (source!="config-discovery" and target!="config-discovery"))];')
    nut = ('$$.(' + CHUNG + loc + '$co := $append($la,$append($c.source,$c.target));'
           '[nut[id in $co].{"id":id,"title":$m(id),"mainstat":mainstat,'
           '"secondarystat":$contains(secondarystat,"chưa rõ") ? "chưa rõ" : secondarystat="nghi đường gọi" ? "đường bị nghi" : secondarystat,"color":color}])')
    # Chữ trên cạnh: chỉ lấy cửa sổ sau cảnh báo (_A, 5 phút). Cửa sổ "nền" (_N) của file đồ thị nằm sát trước cảnh báo nên
    # lẫn lúc lỗi đã bắt đầu, không dùng làm số bình thường.
    canh = ('$$.(' + loc + '$s := function($x){$replace($formatNumber($x,"#,##0"),",",".")};'
            '$ms := function($x){$replace($x>=1000 ? $string($round($x/1000,1)) & " giây" : '
            '$string($round($x,$x>=10 ? 0 : 1)) & " ms",".",",")};'
            '[$c.{"id":id,"source":source,"target":target,"color":color,"thickness":thickness,'
            '"mainstat":$s(detail__so_A) & '
            '(detail__loai="db" ? " lệnh" : $contains(detail__loai,"rabbitmq") ? " tin nhắn" : " lượt gọi") & '
            '(detail__so_A>0 ? " · " & $s(detail__loi_A) & " lỗi" : ""),'
            '"secondarystat":$type(detail__p95_A_ms)="number" ? "p95 " & $ms(detail__p95_A_ms) : "—"}])')
    return page(DT_UID, 'Đồ thị phụ thuộc', [
        {'id': 1, 'type': 'nodeGraph', 'title': 'Đồ thị phụ thuộc — đỏ: nghi là nguồn lỗi · cam: chỉ chậm theo · xám: bình thường hoặc chưa đủ bằng chứng',
         'gridPos': {'x': 0, 'y': 0, 'w': 24, 'h': 20}, 'datasource': INF,
         'description': 'Ẩn các vị trí bình thường không nối với nơi nào có bất thường. Số # là hạng trong bảng xếp hạng. '
                        'Rê chuột vào một nút để xem số trên đường nối, đo trong 5 phút sau cảnh báo; p95: 95% số lượt nhanh hơn mức này.',
         'targets': [infinity('nodes', DO_THI, nut, [(c, 'string') for c in ('id', 'title', 'mainstat', 'secondarystat', 'color')]),
                     infinity('edges', DO_THI, canh, [('id', 'string'), ('source', 'string'), ('target', 'string'), ('color', 'string'),
                                                      ('thickness', 'number'), ('mainstat', 'string'), ('secondarystat', 'string')])],
         'transformations': [{'id': 'organize', 'filter': {'id': 'byRefId', 'options': ref}, 'options': {'renameByName': ten}}
                             for ref, ten in (('nodes', {'mainstat': 'Hạng', 'secondarystat': 'Nhận định', 'color': 'Mức nghi ngờ'}),
                                              ('edges', {'mainstat': 'Trong 5 phút sau cảnh báo', 'secondarystat': 'Thời gian đáp ứng'}))],
         'fieldConfig': {'defaults': {}, 'overrides': []}, 'options': {'nodes': {}, 'edges': {}}}],
        **chung((KQ_UID, 'Kết quả chẩn đoán'), (DS_UID, 'Danh sách sự cố')))


def write(rel, obj):
    p = DASH / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes((json.dumps(obj, ensure_ascii=False, indent=1) + '\n').encode('utf-8'))  # LF trên mọi máy
    print(rel)


def main():
    for d in (incidents(), result(), graph()):
        write(f'10-system/{d["uid"]}.json', d)


if __name__ == '__main__':
    main()
