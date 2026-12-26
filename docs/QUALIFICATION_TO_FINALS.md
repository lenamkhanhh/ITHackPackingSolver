# Dùng lại thuật toán vòng loại cho đơn nhiều cỡ

[Trang chính](../README.md) · [Thí nghiệm J1–J8](BIG_JUMP.md) · [Phân công](CODEX.md) · [Nguồn ngoài](FIELD_NOTES.md)

**Ưu tiên ghép lại kế hoạch và rút ngắn sơ đồ đang gánh nhiều lớp.** Một sơ đồ ít dùng vẫn có giá trị nếu cách xếp của nó áp dụng được cho sơ đồ cùng tỷ lệ đang dùng rất nhiều lớp. Kế tiếp mới thử đổi engine. Đây là đề xuất dựa trên các báo cáo đã lưu. Chưa có lượt chạy mới đo mức tăng.

## 1. Ví dụ thật làm thay đổi thứ tự ưu tiên

Đọc [A, tự đề xuất](../finals_core/results/bench_demo_fast.json) và [B, 50 lớp/bàn, 6 bộ, 8 m](../finals_core/results/bench_demo_fast__stress.json). Trên `9968/free_180`, giữ lịch cắt của A và xét từng tỷ lệ mà cả hai bên đều xếp.

| S, M, L, XL trên một lớp | Lớp A | Lớp B | Dài A (m) | Dài B (m) | Nếu dùng chiều dài B với số lớp A |
|---|---:|---:|---:|---:|---:|
| 1, 1, 1, 1 | 140 | 2 | 3,884817 | 3,814150 | tiết kiệm khoảng 9,89 m |
| 1, 2, 2, 1 | 50 | 96 | 5,720128 | 5,666889 | tiết kiệm khoảng 2,66 m |

Ví dụ dòng đầu, B chỉ dùng sơ đồ này 2 lớp nhưng xếp ngắn hơn khoảng 70,7 mm. Với 140 lớp của A, chênh lệch nhân lên gần 10 m. Cả hai dòng cộng lại tương đương **12,56 m** theo số đã làm tròn trong file. Số bộ từng cỡ giữ nguyên. Cách làm là tách kho bố cục khỏi lịch trải, để một bố cục tốt không bị bỏ đi khi kế hoạch sinh ra nó bị loại.

## 2. Đo cơ hội trên số liệu lịch sử

Mỗi bên có 11 đơn × 3 chế độ, cùng seed 0. Cả 66 dòng đều có cờ hợp lệ, qua kiểm nghiêm và qua kiểm dung sai. Đã tính lại số lượng từng cỡ từ tỷ lệ và số lớp so với file đơn. Với mỗi dòng A, chỉ xét ứng viên cùng mã hàng, khổ, seed, số bộ và chiều dài trong giới hạn A. B dùng tối đa 50 lớp mỗi bàn, A cho phép 100. Khi thay **một sơ đồ**, giữ nguyên lớp và cách chia bàn của A.

| Giả định sau khi đã biết kết quả | Ca A giảm được trên 1 mm | Tổng giảm lý thuyết trong các lựa chọn đã lưu |
|---|---:|---:|
| Chọn nguyên kế hoạch A hoặc B cùng chế độ | 24/33 | 256,86 m |
| Giữ tỷ lệ và lớp A, lấy từng sơ đồ ngắn hơn từ A hoặc B cùng chế độ | 6/33 | 34,00 m |
| Chỉ dùng A, cho mượn từng sơ đồ từ chế độ chặt hơn | 5/33 | 8,02 m |
| Giữ lịch A, xét cả hai nguồn và các chế độ tương thích | 12/33 | 42,19 m |

**Đọc đúng bảng.** Các dòng là bốn phép so riêng, không cộng lại. B tốt hơn A tổng cộng 211,25 m vì còn 9 ca thua làm mất 45,61 m. Con số 256,86 m giả định biết trước lúc nào nên chọn A. Hai lần chạy đã tốn hai ngân sách. Các báo cáo lưu độ dài và tỷ lệ, chưa chứng minh được rằng từng tọa độ sau ghép qua checker. Không đưa các con số này vào bảng thành tích chung kết. Khi B là giới hạn bắt buộc, chỉ 4/33 kế hoạch A lọt qua kiểm tra số bộ và chiều dài nguyên kế hoạch. Không kế hoạch nào trong 4 ca đó tiết kiệm hơn B.

**Cách thử công bằng.** Trong cùng một lượt, gom các tỷ lệ của hai cách chia đơn rồi xếp mỗi tỷ lệ một lần. Giữ phương án đủ đơn hiện có. Khi đổi bố cục, gán lại ID theo đúng từng bản mảnh, giữ khóa và hướng rồi chấm lại file hoàn chỉnh. Cấp cùng hạn giờ, CPU và giới hạn ngoài cho bản đối chứng. Để tách hiệu quả chia đơn khỏi hiệu quả tìm hình, thử lần lượt thay lịch với kho cố định, thay bố cục với lịch cố định, sau đó mới phối hợp cả hai.

<details>
<summary>Tái lập bảng từ thư mục gốc bằng Python, chỉ đọc JSON</summary>

```python
import json,re
from pathlib import Path
from collections import Counter
rank={'one_way':0,'bundle_one_way':1,'free_180':2}
def rows(suffix):
    data=json.loads(Path('finals_core/results/bench_demo_fast'+suffix+'.json').read_text())['rows']
    lookup={(r['case'],r['mode'],r['seed']):r for r in data}
    assert len(lookup)==len(data)==33 and all(r['valid'] and r['strict_ok'] and r['official_ok'] for r in data)
    for (name,mode,seed),r in lookup.items():
        assert mode in rank and seed==0
        counts=Counter()
        for m in r['markers']:
            for pair in m['ratio'].split('-'):
                size,n=re.fullmatch(r'([A-Z]+)(\d+)',pair).groups()
                counts[size]+=int(n)*m['plies']
        assert counts==Counter(json.loads(Path('finals_data',name+'.json').read_text(encoding='utf-8'))['order'])
        assert abs(sum(m['fabric_m'] for m in r['markers'])-r['fabric_m'])<0.0001
    return lookup
a,b=rows(''),rows('__stress')
assert a.keys()==b.keys()
for base,other in [(a,b),(b,a)]:
    print('target', 'A' if base is a else 'B')
    for source in ['whole','same','angles','both']:
        deltas=[]
        for key,r in base.items():
            name,mode,seed=key
            assert r['W']==other[key]['W']
            lim=r['effective_limits']
            def fits(m):
                return m['length_m']*1000<=lim['max_table_len'] and sum(map(int,re.findall(r'\d+',m['ratio'])))<=lim['max_sets']
            alt=other[key]
            if source=='whole':
                if alt['effective_limits']['max_plies']>lim['max_plies']:
                    # Reverse direction: check whether H could be split into allowed spreads.
                    assert lim['max_plies']>0
                if not all(map(fits,alt['markers'])):continue
                gain=r['fabric_m']-alt['fabric_m']
            else:
                pool=[m for data in ([base] if source=='angles' else [base,other]) for (c,t,s),row in data.items() if (c,s)==(name,seed) and (mode==t if source=='same' else rank[t]<=rank[mode]) for m in row['markers'] if fits(m)]
                gain=sum(max(0,m['fabric_m']-m['plies']*min((n['length_m'] for n in pool if n['ratio']==m['ratio']),default=m['length_m'])) for m in r['markers'])
            deltas.append((round(gain,4),name,mode))
        good=[d for d in deltas if d[0]>0.001]
        print(source,len(deltas),len(good),round(sum(d[0] for d in good),2),sorted(good,reverse=True)[:3])
```

`whole` xét nguyên kế hoạch về tỷ lệ và chiều dài. Khi cần có thể chia lại số lớp của một sơ đồ thành nhiều bàn đúng giới hạn. `same`, `angles` và `both` tương ứng ba dòng còn lại. Phép so góc chỉ dùng cho các báo cáo mẫu không kèm khóa hay chỉ định riêng.
</details>

## 3. Mã cũ nào đáng mang sang?

Các link dưới đây cố định ở [main 34acd8a](https://github.com/lenamkhanhh/ITHackPackingSolver/tree/34acd8a2730e997bddfe6abd897f85a1b3e3c570). Tên “finals” trong mã chuẩn bị trước khi công bố đề không đảm bảo đúng hợp đồng đơn nhiều cỡ. Xem [bản tổng hợp cũ](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/34acd8a2730e997bddfe6abd897f85a1b3e3c570/docs/research/bolt300/BOLT_300S_TONG_HOP.md) và [kết quả router](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/34acd8a2730e997bddfe6abd897f85a1b3e3c570/README.md) trước khi triển khai.

| Mã gốc | Giữ lại | Phần phải đổi và phép đo |
|---|---|---|
| [WP26 BS Direct](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/34acd8a2730e997bddfe6abd897f85a1b3e3c570/experiments/wallpaper_router/wallpaper_lib.py#L1358-L1556) | Xếp trực tiếp các mảnh với hướng giới hạn, thử nhiều cách khởi tạo. | Cố định vector cỡ, bỏ mục tiêu tìm thêm bộ. `one_way` chỉ 0°. `free_180` tương ứng gần nhất với B nếu không có góc chỉ định. `bundle_one_way` cần ràng buộc chung góc theo bộ. So với Spyrrow trên cùng một tỷ lệ. |
| [WP22, ô lặp và mép dải](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/34acd8a2730e997bddfe6abd897f85a1b3e3c570/experiments/wallpaper_router/wallpaper_lib.py#L33-L141) | Tách mẫu lặp, chọn đường cắt ở chỗ ít hao. | Với `(4,2,0,0)` thử hai ô `(2,1,0,0)`. Nếu ước chung là 1, chỉ thử ô con và phần dư khi còn giờ. Phân biệt lặp trên mặt vải với trải nhiều lớp. Trừ đúng phần đã xếp. |
| [G2](https://github.com/lenamkhanhh/ITHackPackingSolver/tree/34acd8a2730e997bddfe6abd897f85a1b3e3c570/experiments/g2) và [ghép khối](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/34acd8a2730e997bddfe6abd897f85a1b3e3c570/solver/parity_i1/sblocks.py#L63-L149) | C1 dựng khối, C2 ghép, C3 rút ngắn. | Mỗi khối mang số bộ theo từng cỡ. Chỉ ghép khi tổng vector bằng yêu cầu. Dừng C3 theo mức tiết kiệm H × ΔL thay cho ngưỡng dư để thêm một bộ. |
| [HYBRID](https://github.com/lenamkhanhh/ITHackPackingSolver/tree/34acd8a2730e997bddfe6abd897f85a1b3e3c570/experiments/hybrid_v1) và [ghi sớm](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/34acd8a2730e997bddfe6abd897f85a1b3e3c570/experiments/wallpaper_router/trial_wallpaper.py#L696) | Hai cách tìm khác nhau, lưu nghiệm ngay khi hợp lệ. | Lưu nguyên kế hoạch đủ đơn kèm sơ đồ. Nếu nhánh sau lỗi, chỉ dùng lại nghiệm cùng đơn và cùng ràng buộc. So với một nhánh được dùng toàn CPU. |
| [Big-first](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/34acd8a2730e997bddfe6abd897f85a1b3e3c570/experiments/wallpaper_router/wallpaper_lib.py#L883-L980) | Đặt thân lớn trước, dùng mảnh nhỏ lấp khe. | Thử khi có nhiều cỡ mảnh. Chỉ giữ nếu đặt đủ cả mảnh nhỏ, so với xếp chung ngay từ đầu. |
| [GeoNest](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/34acd8a2730e997bddfe6abd897f85a1b3e3c570/experiments/wallpaper_router/wallpaper_lib.py#L981-L1194) | Tìm mảnh cản ở đầu dải, cho phép dịch chuyển một vùng nhỏ. | Không mở khóa người dùng. So với chọn ngẫu nhiên cùng số lượng và loại, đo số mm rút được × số lớp. |
| [SLP](../experiments/bolt_z300/slp_compact.py) và [WP23 Rust](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/34acd8a2730e997bddfe6abd897f85a1b3e3c570/experiments/wp23_opus_rust/continuous_compact.rs#L469) | SLP đang được dùng. Rust là hướng đối chứng. | Bắt đầu từ cùng tọa độ, giữ hướng và khóa. So thời gian cả chuyển đổi dữ liệu, chấm lại sau làm tròn. |
| [Warm-start cũ](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/34acd8a2730e997bddfe6abd897f85a1b3e3c570/solver/parity_i1/sparrow_warm.py#L36-L125) | Đưa bố cục đã có trở lại bước tìm kiếm. | Không dùng thao tác thêm bộ. Giữ đối tượng nghiệm gốc khi cùng instance, xem kiểm tra API bên dưới. |

## 4. Những chỗ cần xử lý trước khi làm J5

Đọc bản [Spyrrow 0.10.0](https://pypi.org/project/spyrrow/0.10.0/), [đề nghị warm-start](https://github.com/JeroenGar/sparrow/issues/124) và đặc biệt kiểm đúng bản cài. Trên Windows Python 3.12 của nhánh tích hợp, kiểm tra chữ ký và tạo đối tượng ngày 26/12/2026 cho kết quả sau. Chưa gọi bộ giải.

- `StripPackingInstance.solve(self, /, config, progress=None, initial_solution=None)` nhận nghiệm đầu. Cấu hình `total_computation_time=None, exploration_time=7, compression_time=3` tạo thành công. Có `ProgressQueue`. Chưa đo 70/30 có tốt hơn lịch mặc định.
- `sp.PlacedItem('probe',(0.,0.),0.)` báo `TypeError: cannot create 'builtins.PlacedItem' instances`. [_warm_solution](../finals_core/nesting/spyrrow_engine.py#L225-L274) bắt ngoại lệ và có thể chuyển sang chạy từ đầu. Đánh dấu rõ `requested/constructed/accepted/rejected` và lý do. Không tính một lượt yêu cầu rồi rơi về chạy mới là thành công.
- Đề nghị giữ chính `StripPackingSolution` mà engine trả về trong cùng worker và cùng instance. Chỉ dùng tiếp khi tập mảnh, khổ, hệ trục, góc, khe và các giới hạn tương thích. Nếu đã sửa tay hoặc SLP thay tọa độ thì đối tượng cũ không còn đại diện cho bản mới. Không truyền đối tượng Rust giữa tiến trình khi chưa kiểm tra khả năng tuần tự hóa.
- Bản cài không có tham số `overrides`. [Khóa mảnh](../finals_core/nesting/lock_renest.py) có đường dự phòng. Kiểm tra khóa từ tọa độ đầu đến JSON cuối trước khi bật nhánh tối ưu có ghim mảnh.
- [_store](../finals_core/pipeline.py#L355-L377) hiện ghi thẳng kết quả vào khóa. Khi cho nhiều lượt đua cùng tỷ lệ, so dưới cùng khóa đồng bộ, chỉ thay khi hợp lệ và ngắn hơn. Tách bản ghi lần thử thất bại khỏi nghiệm tốt nhất. Không dùng cache từ lần trước để giả làm seed mới.

**Bài kiểm đầu tiên của phiên 05.** Dùng một fixture nhỏ, lấy kết quả thật từ `solve`, truyền lại trực tiếp, kiểm tra trạng thái và chiều dài. Sau đó thử đường dựng lại từ tọa độ. Cuối cùng giả lập nhánh chậm về sau với nghiệm dài hơn hoặc sai góc, xác nhận file tải xuống vẫn là bản tốt đã kiểm. Giao phiên 01 việc nối vào pipeline.

## 5. Tránh lặp lại thí nghiệm ít giá trị

Ở [báo cáo WP21–22](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/34acd8a2730e997bddfe6abd897f85a1b3e3c570/experiments/wallpaper_router/REPORT.md), WP21 ở mode B từng có 7 thắng và 13 thua trên 90 cặp. [WP23](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/34acd8a2730e997bddfe6abd897f85a1b3e3c570/experiments/wp23_opus_rust/REPORT.md) cho thấy cần tách tập phát triển và tập chưa dùng để chọn cấu hình. Không tự động bật ô lặp, tăng số seed hoặc thay Rust cho mọi đơn. Chỉ mở từng hướng khi đối chứng theo mét vải trên đơn nhiều cỡ có lợi.

Không mang sang luật xoay 360°, nghiêng canh ±1–2°, ngưỡng 320 mảnh, khe 1 mm, mốc dừng 120/300 giây hay chỉ số số bộ tối đa của vòng trước. Không trộn 83,02% vòng loại với 80,67% và 81,42% đo trên bài mới.
