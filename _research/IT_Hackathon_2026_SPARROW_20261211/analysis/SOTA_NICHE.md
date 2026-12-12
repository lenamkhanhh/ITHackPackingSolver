# SOTA ngách cho bài "tối đa số kit trên tấm 6000x1500" (nghiên cứu 11/12/2026)

Phạm vi: phần CHƯA phủ (đã phủ: Sparrow, PackingSolver, GFPack++, Nest smarter, Geometry-Aware RL, Santa 2025 sơ lược, CG:SHOP 2024, ROADEF 2018, RKO, SVGnest).
Mức bằng chứng: A = đọc được số liệu/bản thân paper; B = chỉ đọc abstract/snippet/bài tóm tắt; C = blog/web ngành, không kiểm chứng.
Lưu ý trung thực: các trang Kaggle writeup là JS, WebFetch không đọc được thân bài; chi tiết Santa lấy từ snippet tìm kiếm + slide tổng kết DeNA (docswell) + DeepWiki. Không tìm thấy kết quả 2023-2026 nào riêng cho knapsack nesting của Martinez-Sykora / Cherri / Leao / Umetani / Elkeran (những tên này chủ yếu là strip/bin packing, trước 2023).

Quan sát khung bài toán: tấm cao 1500 mm, dài 6000 mm = đúng bài "marker making" (khổ vải 1500, giới hạn chiều dài bàn cắt 6000), chỉ khác là một cỡ (single-size), nhiều bộ giống hệt. Sparrow bản chất là strip-packing (cố định chiều cao, nén chiều dài) nên "n kit -> chiều dài tối thiểu L(n)" là dạng native của nó.

---

## 1. Knapsack / bố trí trên tấm cố định (2023-2026)

| Nguồn | Kỹ thuật | Benchmark / tuyên bố | Bằng chứng | URL |
|---|---|---|---|---|
| Shadoks, CG:SHOP 2024 (hạng 1; 180 instance, 14 đội, container lồi, chỉ tịnh tiến) | ILP độc lập-tập-có-trọng số trên nhiều vị trí ứng viên (tốt tới ~200 item, vượt đó chia container thành lưới ô); greedy trên ~1000-5000 điểm lưới + "push" trượt item tới tường/hàng xóm (hướng pháp tuyến đường kính: dẹt thì trái, béo thì phải); local search "fill" + "dig" (đẩy hàng xóm ra, chèn item mới, đổi nếu tổng giá trị không giảm) | ILP mạnh instance nhỏ (1.0 trên ca 28 item); greedy+LS mạnh instance lớn (atris41643: ILP 0.513, greedy 0.854, +LS 0.877, best 0.911); LS nâng một instance 0.928 -> 0.980 | A | https://arxiv.org/html/2403.20123 |
| Priority-driven nesting trên lưới nguyên phân cấp (SoCG 2024) | Khoá ưu tiên giá trị, giá trị/diện tích, giá trị/diện tích ô lưới | 99.75% tốt nhất, 58.97% tệ nhất trên 180 instance | B | https://d-nb.info/136751388X/34 |
| GeoNest (arXiv 2609.38863, 9/2026) | LNS "nhận biết thất bại": item chưa xếp được ghép với "túi" trống còn lại, tìm "tư thế giải thích" để xác định các item chặn, thả chúng ra và sửa bằng PackingSolver trong subproblem có giới hạn thời gian; GNN+PPO chọn hành động | Container TRÒN, n=48..128, so với PackingSolver cùng ngân sách 650 s: +0.87 điểm utilization (78.37 -> 79.24), CI 95% [0.69,1.05]; zero-shot CAD công nghiệp +0.6. Ablation: LNS không biết thất bại +0.37, FA-LNS chọn ngẫu nhiên +0.66, theo điểm hình học +0.73, MLP +0.77, GNN +0.87. Lợi ích giảm khi n tăng (+1.00/+0.93/+0.67 cho n=48/64/96) | A (số trong paper; preprint v1, 3 seed huấn luyện) | https://arxiv.org/html/2609.38863v1 |
| Sparrow paper (2509.13329) | Tự nói các thành phần chạy trên bài feasibility nên mở rộng được sang bin/knapsack | Chưa có benchmark knapsack nào | B | https://arxiv.org/abs/2509.13329 |
| jagua-rs (INFORMS JoC) | Engine va chạm; có bpp, spp; knapsack ghi "todo" | Không có kết quả knapsack | A | https://github.com/JeroenGar/jagua-rs |
| MergeDJD (arXiv 2603.00484, 3/2026) | Bin packing bất quy tắc: tiền xử lý GỘP các mảnh thành mảnh lớn hơn đều hơn rồi DJD cải tiến (ICAD) | Hơn DJD ở 1083/1089 instance, 515 kỷ lục mới; hoà/vượt best-known ở 17/34 (F) và 20/34 (K) bộ; không so với Sparrow | B | https://arxiv.org/abs/2603.00484 |
| Zhang 2023 (C&OR) 2DIBPP xoay hữu hạn | FFD + bottom-left + đổi mảnh + LS | Cải thiện một số best-known | B | https://www.sciencedirect.com/science/article/abs/pii/S0305054823002629 |
| Wang-Xu-Yang 2026 (EJOR) LNS cho 2D irregular bin packing | LNS bằng nhiễu loạn gán mảnh giữa các bin | Không đọc được abstract | C | (chỉ được trích trong GeoNest) |
| Combinatorial Benders (arXiv 2609.23461) | Chính xác, CHỈ đa giác lồi | Không scale | B | https://arxiv.org/abs/2609.23461 |
| Umetani-Murakami 2022 (EJOR), coordinate descent trên hình raster | Tiền thân của GLS overlap minimisation (Umetani/Imamichi 2008) | strip packing, không knapsack | B | https://arxiv.org/abs/2104.04525 |

Kết luận 1: chưa có paper nào cho thấy GLS overlap-minimisation (Sparrow) thắng trên knapsack; baseline tham chiếu hiện vẫn là PackingSolver (GeoNest dùng nó) và Shadoks. Bài học dùng được: (a) "dig/fill" của Shadoks; (b) LNS nhận biết thất bại, phần không-học đã cho ~85% lợi ích (0.73/0.87).

## 2. Marker making (garment) và thực hành ngành

- Hiệu quả marker điển hình: 80-90% (blog ngành, C): áo thun/basic 82-90, sơ mi 78-85, quần 80-87, jacket 72-80. https://www.apexfashionlab.com/glossary/marker-making , https://textilenotes.com/garment-production/marker-making
- Học thuật: GA hyper-heuristic (thứ tự, phát hiện xoay, chọn thuật toán đặt, Grid-Shaking tốt nhất) đạt 79.5-86.0%. Autex Res. J. 2018. B. https://www.degruyterbrill.com/document/doi/10.1515/aut-2018-0026/html
- Phối nhiều cỡ: 77.8% (1 cỡ) -> 90.7% (10 cỡ). B. https://www.researchgate.net/publication/401299619 . Không áp dụng trực tiếp (bài này là 1 kit giống hệt), nhưng cho thấy "một cỡ" là trần thấp hơn: mốc tham chiếu hợp lý cho mật độ là khoảng 80-85% diện tích tấm, không phải 95%.
- Phối cặp 180 độ: "mảnh khớp tốt với bản sao của chính nó xoay 180 độ", quy tắc này giảm hao 2-3% dù chỉ áp cho hai mảnh liên tiếp cùng loại (nghiên cứu marker, ResearchGate 220251983). B. https://www.researchgate.net/publication/220251983
- Thực hành CAD: mảnh nhỏ (cổ, bo, nẹp) xoay 180 độ quanh mảnh lớn sao cho mũi tên canh sợi vẫn đúng chiều; chế độ "2-way" cho phép 180 độ, "1-way" (vải có chiều) cấm. C. https://audaces.com/en/blog/create-marker
- Lectra Diamino/Modaris: nesting tự động + tương tác + thủ công; thực chất là bài strip-packing khổ vải cố định. Không có số liệu thuật toán công khai. DiVA thesis "Reducing fabric consumption" chạy 4415 thí nghiệm Diamino (không tải được PDF, kết nối bị từ chối). C. https://www.diva-portal.org/smash/get/diva2:1474621/FULLTEXT01.pdf
- Nestra "kit nesting": chỉ đặt kit đủ bộ, khi tấm đầy thì lặp lại layout cho các kit còn lại. Xác nhận thực hành ngành là "nest một block rồi nhân bản". C. https://nestracam.com/en/
- Patent US 11919188: tối ưu một đoạn lặp của pattern cắt rồi lặp lên nhiều đoạn. C. https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/11919188

## 3. Lattice / tuần hoàn / double-lattice

- Stoyan-Pankratov 1999 (EJOR 113): "regular packing" = mảnh tạo thành một đoạn của lattice đơn hoặc double lattice (hai tập, tập thứ hai là tập đầu xoay pi); mô hình phi-function + NLP. A (abstract). https://www.sciencedirect.com/science/article/abs/pii/S0377221798000502
- Stoyan-Patsuk 2000: lattice dày nhất cho MỘT đa giác định hướng, nghiệm chính xác. B.
- Milenkovic 1999/2000: densest translational lattice packing của đa giác không lồi, xử lý tới 4 đa giác. QP-Nest (Jones 2014) chứng minh tối ưu 2-3 hình, 4 hình thì chỉ best-known. Kết luận: phương pháp chính xác KHÔNG scale tới kit 9-40 mảnh. B. https://dl.acm.org/doi/pdf/10.1145/336154.336214 , https://link.springer.com/article/10.1007/s10898-013-0129-z
- Costa-Gomes-Oliveira 2009 (EJOR 192:29-40): 3 heuristic cho đóng gói tuần hoàn quy mô lớn trên tấm chữ nhật: góc song song, góc cách đều, góc tự do; lặp tính cặp vector (v0,v1) và điểm gốc P0 bằng NFP. 7 instance. B. https://www.sciencedirect.com/science/article/abs/pii/S0377221707009320 . Code mở theo ý tưởng này: https://github.com/la667-j/NestingLattice (không kiểm chứng chất lượng).
- Nhóm nhiều đa giác thành "cụm" rồi xem như 1 đa giác: Elkeran 2013 (EJOR 231:757) ghép CẶP đa giác tương đồng bằng tìm đặc trưng khớp, kết hợp cuckoo + GLS, báo cáo cải thiện mọi benchmark thời điểm đó (B). arXiv 2402.17542 mở rộng sang cụm bằng single-linkage với giới hạn kích thước cụm (PDF không đọc được; tuyên bố chưa xác nhận). https://www.sciencedirect.com/science/article/abs/pii/S0377221713005080 , https://arxiv.org/abs/2402.17542
- Shadoks cũng dùng "cluster" nhưng kết quả hỗn hợp, vấn đề scale, dùng dè dặt (A). Cảnh báo quan trọng cho ý tưởng cluster: lỗ bên trong cụm là hao phí cố định.

Santa 2025 (bằng chứng B, snippet + slide DeNA https://www.docswell.com/s/DeNA_Tech/ZX6M7P-2026-02-25-151759 + DeepWiki https://deepwiki.com/jcottaar/packing):
- Cả 5 đội đầu đều khởi tạo từ nghiệm N±1; 3/5 dùng đối xứng điểm cho N chẵn; N>~50 tốt nhất có lõi tuần hoàn ở giữa. Tác giả slide cho rằng nghiệm khởi tạo có thể quan trọng hơn bộ tối ưu.
- Hạng 1 (Cottaar, https://github.com/jcottaar/packing): cố định kích thước vuông, cực tiểu va chạm bằng L-BFGS trên GPU, GA kiểu đảo, chế độ "crystal": GA không đụng cây bên trong tinh thể nhưng relaxation vẫn di chuyển; góc và tỉ lệ ô đơn vị co giãn được mà ít hại mật độ, nên tinh thể "ép" quanh biên.
- Hạng 2 (c-number): nghiệm đầu tuần hoàn chiều cao cố định, rồi LNS "phá, nới lỏng toàn bộ, đặt lại k cây, siết lại" với ràng buộc chiều cao không vượt nghiệm đầu; SA + ILS + beam.
- Hạng 3 (customized Sparrow): thư viện nhiều "băng chữ nhật" nhiều tỉ lệ khung sinh bằng lattice + Sparrow nguyên bản ở nhiều chiều cao; thêm "thiên lệch hướng mềm" về trục chủ đạo (cường độ thích nghi); đối xứng cưỡng bức; "kick" bằng xoay toàn cục nhỏ + scale 1+eps trước mỗi lần chạy; góc lattice tối ưu 22-24 / 202-204 độ. https://www.kaggle.com/competitions/santa-2025/writeups/third-place-solution-a-customized-sparrow-algorit
- Hạng 4: giới hạn góc ở 8 giá trị cách 22.5 độ, mẫu tuần hoàn 3 cột, hậu xử lý SA.
- Công thức thực hành rút ra: (1) sinh nhiều khối tuần hoàn ở nhiều tỉ lệ khung, (2) làm giãn/siết bằng tối ưu cục bộ, (3) ghép khối vào tấm.
- Giới hạn: Santa chỉ có MỘT loại hình (cây 15 cạnh); kit của ta có 6-16 loại, mảnh dẹt dài, nên "lattice của một hình" phải thay bằng "lattice của cụm kit".

## 4. Cutting stock với assortment / bộ giống hệt, phân rã ở quy mô trăm mảnh

- Shadoks chia container thành lưới ô, nhóm item theo độ dốc cạnh dài nhất, giải từng ô độc lập cho >200 item. A. https://arxiv.org/html/2403.20123
- Tiền xử lý GỘP mảnh (MergeDJD, Elkeran pairwise, 2402.17542) giảm độ phức tạp; MergeDJD cho thấy lợi lớn cho dạng cắt nơi nhiều mảnh ghép khít thành mảnh lớn (kit là đúng trường hợp này). B.
- Block lặp trong thực hành (Nestra, patent 11919188, "repeat the same layout"). C.
- Chưa tìm thấy paper nào tối ưu trực tiếp "số bộ hoàn chỉnh tối đa trên một tấm"; đây là khoảng trống, nên mọi ý tưởng dưới đây là suy luận từ các nguồn trên, chưa có kết quả đối chứng.
- GeoNest cho thấy lợi ích của LNS giảm khi n tăng (n=48 -> 96: +1.00 -> +0.67), cảnh báo rằng ở 180-1400 mảnh các thủ thuật cục bộ mất tác dụng, cấu trúc toàn cục (phân rã, tuần hoàn) quan trọng hơn.

## 5. Nesting có học 2025-2026: có thật sự thắng heuristic mạnh không?

- GeoNest (xem mục 1): thắng PackingSolver +0.6~0.9 điểm, nhưng khởi tạo từ chính layout PackingSolver, container tròn, n<=128, preprint. Phần lớn (+0.73) đạt được không cần học. Đánh giá: mức nhỏ nhưng thật, tái dùng ý tưởng không cần ML.
- Geometry-Aware RL (2606.10611): chỉ thắng Sparrow ở tầng 4 đa giác (đã phủ). Không scale. Bỏ qua.
- Abdou et al. 2026 (J. Intell. Manuf. 37(4):1753, "Nest smarter, not harder"): DRL xoay + 2 luật; ảnh 128x128 (độ phân giải thô so với yêu cầu spacing 1 mm trên 6000 mm). Đã phủ. Bỏ qua. https://link.springer.com/article/10.1007/s10845-025-02620-6
- Wang et al. 2026 (Q-learning chọn toán tử trong hyper-heuristic cho open-dimension): không đọc được số liệu. C.
- Kết luận: chưa có bằng chứng học máy thắng Sparrow/PackingSolver ở quy mô trăm mảnh trong hạn 120 s CPU. Không đầu tư.

---

## TOP 5 ý tưởng thử trong 1 tuần (xếp hạng)

1. Block tuần hoàn chiều cao 1500 + DP chọn block (slab/tile decomposition). Dùng Sparrow native ở chế độ strip: chiều cao 1500, giải k kit (k=1..4 hoặc 5) cực tiểu chiều dài L(k); sau đó knapsack đơn chiều (DP) chọn tổ hợp block sum L(k_i) <= 6000 tối đa tổng k; rồi nhân bản block và cho Sparrow nén khớp lại toàn tấm (mảnh ở biên block xuyên vào nhau). Lý do: giảm bài trăm mảnh xuống vài chục mảnh, khớp thực hành "repeat layout" của ngành và nghiệm tuần hoàn chiều cao cố định của hạng 2 Santa; rẻ cài (chỉ là vòng ngoài của Sparrow). Rủi ro: phần dư chiều dài sau DP; xử lý bằng bước 3. Bằng chứng gián tiếp (B/C).
2. Khởi tạo N±1 và nén ở container cố định, với "kick" 1+eps + xoay nhỏ. Cả 5 đội đầu Santa dùng N±1; hạng 3 dùng kick trước mỗi lần chạy Sparrow. Áp cho vòng add-one-kit: nghiệm n kit -> chèn kit n+1 nới lỏng toàn bộ (scale 1+eps) -> Sparrow tách chồng lấn; nếu fail thì lấy nghiệm n+1 thất bại tốt nhất, bỏ một kit khác, thử "đổi kit". Bằng chứng B nhưng nhất quán (5/5 đội), chi phí gần bằng 0.
3. Kit + cặp kit xoay 180 độ làm "siêu mảnh" cho nghiệm gieo (cluster/pairing). Dùng Sparrow ép 1 kit rồi 2 kit (kit thứ hai xoay 180) vào dải hẹp nhất; tính lattice/double lattice của cụm bằng NFP theo Costa 2009 (tham số v0, v1; thử góc song song/cách đều), làm seed cho Sparrow toàn tấm rồi thả tự do. Căn cứ: phối 180 độ giảm hao 2-3% trong marker, Stoyan-Pankratov double lattice, Elkeran pairwise. Rủi ro: lỗ trong cụm; vì vậy chỉ dùng làm seed, không khoá cứng. Bằng chứng B, gap công khai.
4. LNS nhận biết thất bại, không học (GeoNest-Score + "dig" của Shadoks). Khi thêm kit n+1 thất bại: lấy mảnh chưa đặt, tìm túi trống phù hợp nhất, xác định mảnh chặn, thả chúng ra (cùng các mảnh còn lại của kit n+1) và chạy Sparrow/PackingSolver ngắn trên subproblem, cố định phần còn lại. Mục tiêu đo: kéo kit cuối vào được khi thiếu ít diện tích. Kỳ vọng +0.5~0.7 điểm utilization (số GeoNest, container tròn, n<=96; có thể thấp hơn ở n lớn). Bằng chứng A nhưng ngoại suy.
5. Thiên lệch hướng mềm / tập góc rời rạc giai đoạn gieo. Hạng 3 (thiên lệch hướng mềm, thích nghi cường độ) và hạng 4 (góc cách 22.5 độ) dùng để giảm nhiễu xoay; ngành may cũng chỉ cho 0/180 (grainline). Làm: phase 1 giới hạn góc {0, 180} cộng vài góc, hoặc phạt lệch trục chủ đạo; phase 2 bỏ ràng buộc cho xoay tự do để đánh bóng. Bằng chứng B; hiệu quả với mảnh dẹt dài (có xu hướng song song) kỳ vọng tốt, với bài có nhiều loại mảnh chưa chắc.

Không nên làm: học máy/GNN (chưa thắng ở n lớn), phi-function/QP-Nest (tối đa 4 đa giác), jagua-rs knapsack (chưa có), xây lại ILP Shadoks (chỉ tốt <200 item, container lồi, chỉ tịnh tiến).

Nguồn chính: https://arxiv.org/html/2403.20123 , https://arxiv.org/html/2609.38863v1 , https://arxiv.org/abs/2603.00484 , https://www.sciencedirect.com/science/article/abs/pii/S0377221707009320 , https://www.sciencedirect.com/science/article/abs/pii/S0377221798000502 , https://www.sciencedirect.com/science/article/abs/pii/S0377221713005080 , https://www.docswell.com/s/DeNA_Tech/ZX6M7P-2026-02-25-151759 , https://deepwiki.com/jcottaar/packing , https://www.kaggle.com/competitions/santa-2025/writeups/third-place-solution-a-customized-sparrow-algorit
