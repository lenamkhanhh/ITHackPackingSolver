# Research theo phase và thiết kế pipeline IT Hackathon 2026

Cập nhật 10/12/2026. Đây là báo cáo đi kèm mã và thí nghiệm thực tế, kế thừa bản nghiên cứu ngày 06/12. Phân biệt ba mức: **đã đọc nguồn**, **đã tích hợp**, **đã chạy và xác minh cục bộ**. Không coi tên thư viện hay kết quả tác giả là điểm thi của đội.

## 1. Kết luận thiết kế

Lõi phù hợp để thử ngay là **tối ưu hình học**, với các biến vị trí/góc của mảnh, một bộ điều khiển số bộ, và kiểm tra nghiệm độc lập. Không cần biến dữ liệu thành ảnh để giải bài này. ML/DL/RL là các nhánh ứng viên cần thêm bằng chứng về chất lượng và chi phí trên đầu vào cuộc thi.

Pipeline đã viết:

```text
JSON đầu vào
  → kiểm tra dữ liệu và tính diện tích/bộ, cận trên diện tích
  → baseline xếp hộp bao theo hàng, thử hai cách chọn hướng
  → chọn n bộ để thử
  → Sparrow hoặc portfolio PackingSolver + Sparrow
  → chọn cửa sổ dài L theo số bộ hoàn chỉnh
  → bỏ mảnh dư, gán set_id đủ quantity của từng loại
  → khớp phép quay/dời và kiểm tra hình gốc bằng double
  → JSON đầu ra + metrics + trace của từng lần thử
```

Hai solver được phối hợp ở mức portfolio: chạy các ứng viên, kiểm tra độc lập và giữ nghiệm hợp lệ tốt nhất. Chưa chia sẻ trạng thái nội bộ giữa chúng. Chưa triển khai GA GPU, LNS cấp cụm hay huấn luyện mạng. Những phần đó được nghiên cứu và đặt đúng vị trí trong roadmap, không gắn tên vào prototype khi chưa thực hiện.

## 2. Phase 0 — Khóa đúng hợp đồng bài toán

Tấm 6000 × 1500 mm; đa giác đơn có thể lõm và hình tròn; xoay tự do, không lật, không đổi kích thước; khoảng cách giữa mọi cặp mảnh ≥ 1 mm; được chạm mép vải; chỉ nhận bộ hoàn chỉnh. Đầu ra là tọa độ các đỉnh theo đúng thứ tự ban đầu, hoặc tâm tròn. Nguồn: [đề chính thức](https://drive.google.com/file/d/1njmnKPSuhtUYkZwaulVTtCOkXdtalkSG/view).

Với diện tích một bộ A, cần tối đa n, tương đương tối thiểu WA = LW − nA. Không dùng diện tích phủ bởi một tập mảnh thiếu loại làm hàm mục tiêu cuối. Một mảnh của bộ 1 được phép nằm giữa các mảnh bộ 2; set_id chỉ là nhóm logic.

Cận trên n ≤ floor(LW/A) bỏ qua khe và lãng phí hình học. Heuristic thất bại ở n không chứng minh n bất khả thi. Thời gian hai phút được dùng làm mục tiêu tổng wall time; cách đo chính thức vẫn cần theo công bố BTC.

**Đã làm:** đọc lại văn bản gốc, tạo bộ kiểm tra cục bộ theo mô tả. **Chưa có:** kết quả từ checker chính thức của BTC. Không sửa checker/demo hoặc chuẩn đánh giá gốc.

## 3. Phase 1 — Dữ liệu, biểu diễn và hình học

[Dataset BTC](https://github.com/miqua2308/ITHackathon) ở commit `74dc598ba24ae50e4b483cc6d452a932927db66c` vẫn là bản đã audit: 1000 JSON đầu vào, không có nghiệm chuẩn hay nhãn góc/vị trí. Audit trước đã duyệt toàn bộ file: 6–16 loại, 9–40 mảnh/bộ, 4–96 đỉnh, không có hình tròn trong train; khoảng 71,87% loại mảnh lõm. Chi tiết giữ trong báo cáo ngày 05/12 và dataset_per_file.json.

Giữ tọa độ vector và đỉnh gốc là hợp lý nhất: không mất thông tin do raster hóa, thuận tiện xuất đúng định dạng, không phải xử lý ảnh. Nếu thêm CV/GNN/Transformer sau này, đó là cách học biểu diễn, không thay ràng buộc hình học cuối.

Tách ba biểu diễn:

1. Hình gốc double để kiểm tra và xuất.
2. Hình/proxy nội bộ solver phục vụ tìm kiếm nhanh.
3. Hộp bao và STRtree để sàng lọc cặp cần tính khoảng cách.

Sparrow dùng engine jagua-rs; SVGnest minh họa NFP và tối ưu thứ tự; Nester RL dùng CGAL/NFP. Chúng là những lựa chọn hình học khác nhau, không bắt buộc ghép cả ba engine. Nguồn: [Sparrow](https://github.com/JeroenGar/sparrow), [SVGnest](https://github.com/Jack000/SVGnest), [Nester](https://github.com/alehuger/rl_nester), [STRtree](https://shapely.readthedocs.io/en/stable/strtree.html).

**Đã tích hợp:** Shapely cho hình gốc, STRtree và khoảng cách; NumPy cho biến đổi; Sparrow qua spyrrow. Hình tròn trong adapter Sparrow dùng đa giác ngoại tiếp 64 cạnh; checker vẫn tính hình tròn giải tích. Đây là xấp xỉ bảo thủ cho tìm kiếm, có thể giảm chất lượng chứ không cho phép mảnh giao nhau.

## 4. Phase 2 — Sinh nghiệm đầu và baseline

Các hướng có thể dùng: bottom-left/NFP, best-fit, xếp hộp bao, hoặc greedy có tiêu chí diện tích/độ cao/độ lõm. Baseline cần nhanh, tạo đúng đủ bộ và có đầu ra hợp lệ trước khi thử cải thiện.

Prototype dùng **best-fit decreasing theo chiều cao các hộp bao, xếp theo hàng**, thử hai chính sách chọn hướng 0°/90°. Đây là baseline hộp bao, không phải bottom-left polygon/NFP và không nhận là thuật toán SOTA. Các cận tìm kiếm chỉ giúp giới hạn số lần dựng nghiệm; thất bại của cách xếp này không phải chứng minh tối ưu.

[Shadoks CG:SHOP 2024](https://drops.dagstuhl.de/entities/document/10.4230/LIPIcs.SoCG.2024.84) kết hợp greedy/ILP tạo nghiệm rồi local search. [SVGnest](https://github.com/Jack000/SVGnest) phối hợp NFP và GA. Bài học áp dụng là tách chất lượng decoder khỏi cơ chế tìm kiếm; không lấy kết quả hai nguồn này để dự đoán trực tiếp điểm thi.

## 5. Phase 3 — Quyết định số bộ cần thử

Chọn n, tạo đúng n × quantity cho mọi loại rồi giải strip packing với chiều cao W. Nếu chiều dài sau nén ≤ L thì có nghiệm cho n bộ. Có thể tăng n hoặc thử lại nhiều seed. Nếu strip dài hơn L, vẫn có thể thu hồi một số bộ từ một cửa sổ hợp lệ.

Prototype thử tối đa bốn ứng viên. Điểm bắt đầu lấy khoảng 82% cận diện tích, đồng thời không thấp hơn baseline + 1; thành công thì tăng một, chưa thành công thì giảm một nhưng vẫn nhắm vượt incumbent. Đây là lịch heuristic công khai, chưa tối ưu bằng dữ liệu đánh giá. Không gọi nó là binary search chứng minh được số bộ tối đa.

Điểm quan trọng khi chuyển bài: strip solver tối ưu chiều dài cho một danh sách cố định; bài thi tối ưu số bộ trong một tấm cố định. Bộ điều khiển và bước đủ bộ phải tồn tại bên ngoài solver.

## 6. Phase 4 — Tìm kiếm vị trí/góc và nén bố trí

### Sparrow: nhánh đã chạy

[Paper Sparrow v4](https://arxiv.org/html/2509.13329v4) chuyển strip packing thành chuỗi bài khả thi: làm bố trí chật hơn, xử lý va chạm bằng separation/guided local search, cân bằng khám phá và nén. Đây là hướng trực tiếp phù hợp với đa giác lõm và xoay liên tục.

Prototype chạy `spyrrow==0.10.0`. Đọc sdist xác nhận wrapper này pin Sparrow ở `b8ef03312b7a195895f6c5332c6674dd78420ede` và jagua-rs `2.0.0`; **không đồng nhất nó với HEAD Sparrow hiện tại** `6186a79ecc33...`. API xác nhận góc kết quả là độ, quay quanh gốc rồi tịnh tiến; đầu vào shape cần list các tuple. Nguồn: [API](https://spyrrow.readthedocs.io/en/latest/api.html), [PyPI](https://pypi.org/project/spyrrow/0.10.0/).

### PackingSolver: nhánh đã chạy

[PackingSolver irregular](https://fontanf.github.io/packingsolver/irregular.html) hỗ trợ hình lõm, tròn, các loại mục tiêu, xoay và khe. Prototype dùng binary Windows từ release `latest`, bài `open-dimension-x`, cùng demand n bộ, cấm mirror và item-item spacing 1,05 mm. Adapter khôi phục tọa độ từ góc/x/y trên hình gốc, sau đó xác minh lại.

Binary tải trong lần nghiên cứu có SHA-256 của ZIP `124cdb1d4be7ea57b35c9e058915ab2273abe86cc9d4476bec719489e4ca8ca3`. Tag `latest` có thể thay đổi; môi trường và hash exe được ghi trong environment.json. HEAD repo quan sát ngày 10/12 là `b8653b9db56aaf2193118f9ca7dedf0b52f0399c`; không tự suy binary có đúng commit này nếu release không chứng minh.

### Santa 2025: các kỹ thuật mạnh cần chuyển đổi

- [Hạng nhất, Jeroen Cottaar](https://www.kaggle.com/competitions/santa-2025/writeups/1st-place-genetic-algorithm-and-gpu-relaxation), [code tác giả](https://github.com/jcottaar/packing): GA nhiều quần thể + GPU relaxation/BFGS/L-BFGS trên biến hình học. Dùng PyTorch/CuPy không có nghĩa là học sâu. Cần thay hàm va chạm cây thông bằng đa giác bất kỳ và bổ sung khe/bộ.
- [Hạng nhì KiRaRe](https://github.com/terry-u16/santa2025): khởi tạo mật độ cao, nới lỏng → gỡ/đặt lại nhiều cây → nén, phối hợp LNS/BS/ILS/SA. Mẫu lặp của cây giống nhau và chi phí tối ưu offline khác test mới 120 giây.
- [Hạng tư](https://www.kaggle.com/competitions/santa-2025/writeups/4th-place-hybrid-packing-with-sparrow-manual-str): phối hợp Sparrow, cấu trúc chỉnh tay và thay vùng. Phần dựng tay theo test không phải phương án cho bài thi yêu cầu hình mới.

**Chưa tích hợp:** GA/GPU relaxation và LNS cấp cụm của Santa. Bước thử nhiều seed trong prototype chỉ là multi-start, không đổi tên thành GA/LNS.

## 7. Phase 5 — Thu hồi đủ bộ và phối hợp ứng viên

Với một strip dài hơn tấm, cắt cố định bên trái có thể loại đúng một loại mảnh hiếm và làm mất nhiều bộ. Prototype xét các cửa sổ chiều dài L − 0,01 tại các sự kiện biên hộp bao của mảnh. Với cửa sổ s, số bộ là:

```text
n(s) = min_p floor(số mảnh loại p nằm trọn trong cửa sổ s / quantity_p)
```

Chọn cửa sổ theo n trước, tổng số mảnh sau. Sau đó lấy đúng n × quantity từng loại và gán set_id. Những mảnh bị bỏ không nằm trong JSON cuối. Đây là bước hậu xử lý chuyên cho mục tiêu đủ bộ; chưa có ablation riêng để định lượng mức lợi của nó.

Portfolio hiện chạy một lượt PackingSolver rồi ba lượt Sparrow trong cùng tổng ngân sách; phương án Sparrow chạy bốn lượt Sparrow. Cả hai giữ baseline đã kiểm tra và chỉ thay khi ứng viên hợp lệ có nhiều bộ hơn. Cần xem kết quả thực nghiệm mới biết thêm PackingSolver có đáng thời gian hay không.

Kết quả thực tế: portfolio hơn Sparrow một bộ ở case 000336 (12 so với 11); trace xác nhận chính PackingSolver tạo ứng viên 12 bộ. Năm ca khác hòa về số bộ. Ca 000181 vẫn ở baseline 18 bộ khi tăng budget lên 110 giây. Ưu tiên tiếp theo là ablation cách chọn n dựa tỷ lệ chiều dài strip hoặc thử khoảng gần incumbent; chưa có bằng chứng controller thay thế tốt hơn nên giữ nguyên mã đã benchmark.

## 8. Phase 6 — ML/DL/RL nếu mở rộng

### GFPack++ — học trường gradient

[ICCV 2025 paper](https://openaccess.thecvf.com/content/ICCV2025/papers/Xue_GFPack_Attention-Driven_Gradient_Fields_for_Optimizing_2D_Irregular_Packing_ICCV_2025_paper.pdf), [repo](https://github.com/TimHsue/GFPack-pp). Mạng học trường hướng cải thiện bố trí từ teacher demonstrations; có attention/GNN và sửa hình học. Repo yêu cầu môi trường Conda, native extensions `calutil`/`rmspacing`, dữ liệu và checkpoint ngoài. Chưa tải checkpoint/chạy inference; không có điểm trên bộ thi này. Cần kiểm tra scale, số mảnh, khe và mục tiêu trước khi đưa vào portfolio.

### Geometry-Aware RL / Nester — học quyết định cải thiện bố trí

[Paper](https://arxiv.org/html/2606.10611v3), [repo](https://github.com/alehuger/rl_nester). Polygon Transformer/PPO, chọn góc và vị trí dựa NFP. README hiện yêu cầu Python 3.12, CUDA và wheel CGAL Linux cp312, khác môi trường Python 3.14 Windows đang chạy. Kết quả P4/P8 và protocol nhiều GPU/episode không là chứng cứ suy luận 120 giây trên hàng trăm mảnh. Chưa train/chạy checkpoint.

### Hyper-heuristic / RKO / Nest smarter

[Q-learning hyper-heuristic](https://doi.org/10.1016/j.cor.2025.107279) chọn toán tử cấp thấp bằng Q-table; đây là một cách đưa RL vào bộ điều khiển, không bắt buộc học x/y từng mảnh. [RKO 2026](https://doi.org/10.1111/itor.70246) dùng random keys và portfolio 11 heuristic để giải biến thể tối ưu phần thừa liên thông. [Nest smarter](https://link.springer.com/article/10.1007/s10845-025-02620-6) là hướng vision/RL lai. Với hai nguồn Q-learning và các paper mới chỉ đọc được abstract/preview, không tự thêm chi tiết triển khai hay xếp hạng vượt đối chứng.

Thứ tự mở rộng hợp lý: dùng solver tạo nghiệm best-known có provenance → split theo họ hình → học chọn solver/số bộ/toán tử → so với controller cố định cùng ngân sách. Chỉ sau khi có lợi ổn định mới thử policy trực tiếp hoặc diffusion/score model. Nhãn teacher là best-known, không phải nghiệm tối ưu chứng minh.

## 9. Phase 7 — Checker, độ chính xác và deadline

Checker cục bộ độc lập với hai engine tìm phép quay/dời tốt nhất bằng số phức, giữ thứ tự đỉnh, kiểm tra sai lệch tối đa 1e−6 mm. Trên hình khớp, kiểm tra biên và khoảng cách; polygon–polygon dùng Shapely; circle–circle/circle–polygon dùng khoảng cách giải tích. STRtree giảm cặp cần xét, không dùng ảnh làm checker.

Thông số thử nghiệm ảnh hưởng nghiệm, được công khai:

- Solver yêu cầu khe 1,05 mm, hơn đề 0,05 mm để chịu sai số float32.
- Chiều cao strip W − 0,02 mm; sau dịch bố trí chừa khoảng 0,005 mm ở mép.
- Sparrow cho xoay liên tục, không mirror; simplify inflation tolerance 0,001 theo wrapper.
- Ba worker trong Sparrow; seed từng lượt là 42, 43, 44, 45.
- Thử tối đa bốn lượt; giữ 8 giây cho xử lý cuối và giới hạn tiến trình con.

Khe tăng/biên bảo thủ có thể tốn một bộ ở ca sát ngưỡng; phải đo trước khi giảm. JSON lưu đầy đủ độ chính xác float Python và được đọc lại để check sau khi tiến trình CLI kết thúc.

Seed cố định **không bảo đảm bit-for-bit** vì solver chạy nhiều luồng và dừng theo wall time; số thao tác thay đổi theo tải máy. Wrapper hỗ trợ max_evaluations nhưng prototype chưa dùng nó; muốn benchmark lặp lại chặt cần một chế độ đánh giá theo work budget và nhiều seed.

## 10. Ma trận nguồn, vai trò và trạng thái

| Hướng | Biến thể gốc / giới hạn | Phase có ích | Trạng thái ở đây |
|---|---|---|---|
| Sparrow | Strip, đa giác lõm, liên tục | Separation/nén, tạo ứng viên | Đã tích hợp và chạy |
| PackingSolver | Nhiều biến thể irregular | Decoder/tìm kiếm/đối chứng | Đã tích hợp và chạy |
| SVGnest / [Deepnest](https://github.com/deepnest-next/deepnest) | NFP + GA, workflow SVG | NFP, thứ tự, cách dùng | Đã nghiên cứu; chưa chạy |
| Santa 2025 hạng 1 | Cây giống nhau, tối ưu offline | GA + GPU relaxation | Đã đọc code; chưa chuyển sang rập |
| Santa 2025 hạng 2 | Cây giống nhau | LNS/SA/ILS/BS | Đã đọc mô tả tác giả; chưa chuyển |
| Santa 2025 hạng 4 | Lai Sparrow và chỉnh cấu trúc | Portfolio/sửa vùng | Nghiên cứu writeup |
| CG:SHOP 2024 Shadoks | Knapsack, chỉ tịnh tiến | Greedy/ILP + local search | Nghiên cứu paper/code |
| RKO 2026 | Irregular + phần thừa tái sử dụng | Portfolio decoder/góc | Nghiên cứu paper; chưa chạy |
| GFPack++ ICCV 2025 | Learned gradient + geometric repair | Học proposal | Nghiên cứu; chưa inference |
| Geometry-Aware RL 2026 | PPO/NFP, ít đa giác trong benchmark | Học lựa chọn thao tác | Nghiên cứu; chưa inference |
| Nest smarter | Vision/RL hybrid | Góc/thứ tự/vị trí | Nghiên cứu; chưa chạy |
| HHQL 2026 | Q-learning chọn heuristic | Controller toán tử | Abstract/preview; chưa chạy |
| LNS 2026 | Bin packing, limited rotations | Gỡ/đặt lại và assignment | Abstract/preview; chưa chạy |
| B&B-and-check 2026 | Dotted-board rời rạc | Cận/chứng minh trên mô hình | Abstract/metadata; chưa chạy |
| ROADEF 2018 | Kính chữ nhật, defects, guillotine | Quy trình benchmark | Khác hình học; không tích hợp |
| AHC040 | Hộp chữ nhật, quan sát nhiễu | Search/beam dưới budget | Khác ràng buộc; không tích hợp |

Nguồn bổ sung: [LNS 2026](https://doi.org/10.1016/j.ejor.2026.06.039), [B&B-and-check 2026](https://doi.org/10.1016/j.cor.2026.107535), [ROADEF 2018](https://www.roadef.org/challenge/2018/), [AHC040](https://atcoder.jp/contests/ahc040/tasks/ahc040_a?lang=en), [ESICUP datasets](https://github.com/ESICUP/datasets), [OR-Datasets](https://github.com/Oscar-Oliveira/OR-Datasets).

## 11. Phạm vi research và những điều không được tuyên bố

Đợt 06/12 đã đọc sâu các nguồn quan trọng và lưu paper/code. Đợt này kiểm tra lại API, repo/phiên bản, nguồn các cuộc thi và thực thi hai engine. source_index.json gom 56 URL duy nhất từ báo cáo cũ và các tài nguyên bổ sung; **56 URL không có nghĩa là 55 paper đã đọc toàn văn**. Các lần HTTP 404/403 giữ trong log, không dùng làm bằng chứng nội dung.

Đã tìm lại cùng cuộc thi bằng các biến thể “IT Hackathon 2026 github packing” và “IT Hackathon 2026 xếp rập lời giải”. Không có căn cứ đủ để tuyên bố đội khác không làm cách này. Các hạng mục doanh nghiệp/nhà cung cấp và công cụ mở được giữ ở báo cáo cũ: AutoNester-T, AccuNest, SVGnest/Deepnest. Không có benchmark công bằng chung để xếp hạng sản phẩm thương mại. Không có hệ sinh thái blockchain trong bài nên mục same-chain không áp dụng.

Không tuyên bố: mọi SOTA đều đã được chạy; prototype là SOTA của cuộc thi; multi-start là GA/LNS; GPU optimization là DL; chứng minh tối ưu liên tục bằng kết quả mô hình rời rạc; kết quả cục bộ đã qua checker BTC; hay train có nhãn tối ưu.

Các thuật toán nền này đều có prior art. Những câu hỏi cần thí nghiệm riêng là controller theo bộ, portfolio theo đầu vào, sửa vùng và learned operator selector có cải thiện tổng WA trong ngân sách hay không. Chưa có ablation đầy đủ để gọi đó là đóng góp mới.

## 12. Tài liệu và kết quả thực thi

- `E2E_RESULTS.md`: bảng số bộ, WA, thời gian và verdict sau khi benchmark xong.
- `pipeline.py`: solver CLI, hai adapter và checker cục bộ.
- `test_pipeline.py`: kiểm thử đúng/sai hình học, adapter thật, CLI và fallback.
- `benchmark.py`: chọn case trước, chạy tuần tự, đọc lại JSON và check, ghi SHA.
- `environment.json`, `requirements.txt`: môi trường thực tế.
- `artifacts/paired_40s_v2/plan.json`, `results.json`, `results.csv`: kế hoạch và số đo.
- `sources/`: snapshot nguồn, API, release, sdist, repo SHA; tài liệu sâu trước đó nằm ở hai thư mục research 05/12 và 06/12.
- `COMMANDS.md`, `artifacts_manifest.json`: lệnh và danh mục artifact.

Hạn chế thực nghiệm: mẫu chọn theo phân vị diện tích/bộ và một smoke case đã dùng; không ngẫu nhiên độc lập, không phải test ẩn, chỉ một seed gốc, chưa đo peak RAM hay chạy hết 1000 file. Báo cáo kết quả cục bộ, không suy ra thứ hạng cuộc thi.
