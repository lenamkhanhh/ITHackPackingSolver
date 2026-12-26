# BOLT · Những gì đã có trong nghiên cứu và sản phẩm

**Mục tiêu ngày 26/12/2026.** Chọn thành phần có thể áp dụng vào phần mềm trong một ngày thi. Đánh giá theo yêu cầu thực tế của xưởng và quy tắc chấm của BTC.

## Phạm vi đối chiếu

| Mã | Cần kiểm chứng | Từ khóa và các cách gọi để tra |
|---|---|---|
| A | Khớp từng cỡ và số lượng đơn | cut order planning, cutting order, exact demand, size assortment, size ratio, apparel |
| B | Chọn sơ đồ, số lớp, bàn trải | marker planning, lay planning, stack height, ply count, spreading, cutting room |
| C | Xếp hình thật và rút chiều dài | garment nesting, marker making, irregular strip packing, translation packing, marker length |
| D | Hướng cố định hoặc phụ thuộc bộ | grainline, nap, one way, nap either way, bundle orientation, 180 degrees |
| E | Đo rồi thay đổi cả kế hoạch | adaptive pool, column generation, dual prices, restricted master, matheuristic, feedback |
| F | Giữ phương án tốt và sửa một vùng | partial solution, re-nest, lock, local search, large neighborhood, compaction |
| G | Hỗ trợ ra quyết định, kiểm đầu ra | interactive marker, cut report, plan alternatives, CAD, import export, verifier |

Các dấu ✓, ~ và ? ở phần đối chiếu lần lượt có nghĩa là nguồn xác nhận chức năng, chỉ có một phần tương tự và chưa đủ dữ liệu để kết luận. Dấu ? không hàm ý một sản phẩm thiếu chức năng.

## Chọn nguồn theo đúng bài toán

| Nguồn | A | B | C | D | E | F | G | Phần áp dụng |
|---|---|---|---|---|---|---|---|---|
| [M’Hallah & Bouziri](https://onlinelibrary.wiley.com/doi/10.1111/itor.12104) | ~ | ✓ | ✓ | ? | ~ | ? | ? | Phối cỡ, số lớp và xếp rập cùng nhau |
| [Xu, Thomassey & Zeng](https://doi.org/10.1007/s00170-019-04866-w) | ~ | ✓ | ~ | ? | ~ | ? | ? | Dùng chiều dài giác thật cho bài toán số lớp |
| [Nunes và cộng sự](https://onlinelibrary.wiley.com/doi/10.1111/itor.70286) | ~ | ✓ | ~ | ? | ✓ | ? | ? | Mở rộng kho sơ đồ theo nhu cầu |
| [Song & Bennell](https://eprints.soton.ac.uk/352258/) | ~ | ~ | ✓ | ? | ✓ | ~ | ? | Dùng giá trị biên để sinh cột |
| [Sparrow](https://arxiv.org/html/2509.13329v1) | ? | ? | ✓ | ~ | ? | ✓ | ? | Tìm rồi ép sơ đồ sản xuất |
| [FittedGenes](https://arxiv.org/abs/2611.28022) | ? | ? | ✓ | ~ | ? | ~ | ? | Nhận biết đặc trưng rập, giữ nguyên mọi đường viền khi áp vào đề |
| [Shapeshifter Prophet](https://shapeshifter.com/platform) | ~ | ✓ | ✓ | ~ | ~ | ? | ✓ | So nhiều cách phối cỡ trên cùng đơn |
| [Gerber AccuPlan](https://www.gerbertechnology.com/technical-textiles/nesting/accuplan/) | ~ | ✓ | ~ | ? | ? | ? | ✓ | Liên hệ giữa đơn, vải và kế hoạch |
| [Optitex Marker](https://optitex.com/products/marker/) | ? | ~ | ✓ | ~ | ? | ~ | ✓ | Mức tự động hóa và các ràng buộc ở khâu giác |

Bảng mô tả bằng chứng công khai. Các hãng bán phần mềm ít khi công bố hàm mục tiêu hay mã nguồn. Không suy ra họ dùng đúng MILP, Sparrow hoặc bộ sinh cặp bên dưới. Không dùng tỷ lệ tiết kiệm trong quảng cáo làm kết quả của BOLT.

## 1. Phối cỡ và số lớp

- **M’Hallah & Bouziri, 2016.** [Heuristics for the combined cut order planning two-dimensional layout problem in the apparel industry](https://onlinelibrary.wiley.com/doi/10.1111/itor.12104) gần đề nhất về mục tiêu. Tóm tắt xác nhận cách kết hợp chọn sơ đồ và bố trí hình. Không suy ra giới hạn thời gian hoặc điểm số từ abstract.
- **Xu và cộng sự, 2020.** [Bài đầy đủ, mục 2.2 và 3.1](https://doi.org/10.1007/s00170-019-04866-w) dùng Lectra Modaris/Diamino để lấy thông tin sơ đồ cho mô hình số nguyên. Sát với việc phân biệt cột dự đoán và cột có hình đã kiểm. Nghiên cứu còn xét chi phí trải và cắt. Ở đây chỉ tối thiểu hóa tổng vải khi chọn kết quả chính.
- **Nunes và cộng sự, 2026.** [An adaptive lexicographic MILP approach for cut order planning](https://onlinelibrary.wiley.com/doi/10.1111/itor.70286) đặt thứ tự các mục tiêu và mở rộng cơ sở sơ đồ. Dựa trên abstract nhà xuất bản. Đề BTC quy định đúng số lượng là điều kiện bắt buộc, nên không cho phép bù thiếu bằng một hệ số phạt.
- **Song & Bennell, 2014.** [Bản tác giả, mục 2–3, 4.3–4.4 và kết luận](https://eprints.soton.ac.uk/352258/1/Song%2526Bennell_JORS_final.pdf) kết hợp sinh cột và beam search. Khi chuyển từ tấm cố định sang cây vải, thay giá một tấm bằng chiều dài thật. Đề của đội cần đẳng thức theo cỡ. Tìm cột bằng heuristic không chứng minh rằng đã hết cột tốt.
- **SCIP.** [Ví dụ định giá cột](https://www.scipopt.org/doc/html/BINPACKING_PRICER.php) giải thích vì sao dùng giá đối ngẫu ở bài toán giới hạn. Đây là nguồn cho cách lọc ứng viên, không phải yêu cầu đổi thư viện.
- **Dinkelbach.** [Phân tích phương pháp tối ưu phân thức](https://ideas.repec.org/a/inm/ormnsc/v22y1976i8p868-873.html) là cơ sở cho việc đổi bài tìm tỷ số sang các bài toán có tham số. Bản thử dùng nó để tính chiều dài hòa vốn khi thêm một tỷ lệ vào kho cố định.
- **Rose & Shier, 2007.** [Cut scheduling in the apparel industry](https://doi.org/10.1016/j.cor.2005.12.001) hữu ích khi cần liệt kê phương án đủ đơn. Theo tóm tắt, trọng tâm là số lượt trải, trong khi đề chấm trên lượng vải.

## 2. Xếp mảnh thật và thu ngắn sơ đồ

| Nguồn và mức đã kiểm | Cách chuyển vào BOLT | Hạn chế |
|---|---|---|
| [Sparrow, mục 8–9](https://arxiv.org/html/2509.13329v1), [repo gốc](https://github.com/JeroenGar/sparrow) | Tách việc dựng bố cục, xử lý chồng lấn và giảm chiều dài. Giữ vài bố cục để tiếp tục | Tối ưu một sơ đồ, chưa biết sơ đồ này cần bao nhiêu lớp |
| [Burke và cộng sự, 2007](https://www.sciencedirect.com/science/article/pii/S0377221706001639), tóm tắt và hình | Vùng dịch gây va chạm giữa hai đa giác thường được mô tả bằng no-fit polygon. Có thể lấy lát cắt khi cố định y | Đa giác lõm và tiếp xúc biên đòi hỏi xử lý số cẩn thận |
| [Li & Milenkovic](https://www.sciencedirect.com/science/article/abs/pii/037722179500021H), abstract | Cho nhiều mảnh cùng chuyển động, tối ưu cục bộ theo vị trí | Các thứ tự tiếp xúc khác nhau làm bài toán tổng thể khó |
| [Umetani và cộng sự](https://onlinelibrary.wiley.com/doi/abs/10.1111/j.1475-3995.2009.00707.x), abstract | Tìm vị trí khi chỉ thay một trục. Xem hướng ngang và dọc luân phiên | Có bước cho phép chồng lấn tạm thời. BOLT phải bảo vệ đầu ra hợp lệ |
| [Umetani & Murakami](https://arxiv.org/abs/2104.04525), tóm tắt và mô tả biểu diễn | Nén các đoạn liên tiếp trên hàng và cột để sàng lọc nhanh | Lưới thô có thể bỏ lỡ khe nhỏ. Phải xét lại đường viền |
| [Imamichi, Yagiura & Nagamochi](https://www.sciencedirect.com/science/article/pii/S1572528609000218), abstract và phần đầu | Đổi vị trí rồi giải lại bài tách mảnh cho vùng cục bộ | Chỉ chấp nhận bước cuối khi đã hết giao nhau |
| [Nesting bằng phân nhánh và kiểm tra](https://www.sciencedirect.com/science/article/pii/S030505482600153X), tóm tắt | Sau khi sinh một danh sách vị trí cho vài mảnh, chọn một vị trí mỗi mảnh, loại cặp xung đột sớm | Tính chính xác chỉ trên tập vị trí rời rạc đang xét |
| [Tsao và cộng sự](https://www.sciencedirect.com/science/article/pii/S1568494622002836), tóm tắt và giới thiệu | So xếp chung nhiều cỡ với xếp riêng, dùng ràng buộc hướng | Bỏ thao tác lật. Không có bằng chứng cần PSO để thắng mốc hiện tại |
| [FittedGenes](https://arxiv.org/html/2611.28022v1), [mã nguồn](https://github.com/fittedgenes/GarmentCode-Nesting) | Dùng hình rập và nhóm chi tiết để kiểm tính thực tế của phát sinh mẫu | Bài cho tách và điều chỉnh panel. Hai phép đó vi phạm yêu cầu giữ từng đỉnh của BTC |

## 3. Tư duy thi thuật toán

- [ICPC World Finals 2015, Ship Traffic](https://icpc.global/worldfinals/problems/2015-ICPC-World-Finals/icpc2015.pdf#page=17) và [lời giải trang 6](https://per.austrin.se/icpc/finals2015solutions.pdf#page=6) đổi bài tránh va chạm thành hợp các khoảng cấm. Với BOLT, đại lượng chạy là độ dịch x. Phần phát triển thêm nằm ở cách xử lý từng lát có nhiều đoạn của mảnh lõm.
- [IOI 2009, Raisins](https://ioinformatics.org/files/ioi2009problem4.pdf) gợi cách tách một việc cắt lớn thành các bài con có trạng thái đủ nhỏ. Ở đây trạng thái là tập mảnh chưa dùng. Chỉ tối ưu cách chọn dải trong kho, không đặt điều kiện cắt thẳng lên toàn bộ bài toán rập.
- [Berkeley, ép bố cục VLSI theo đồ thị ràng buộc](https://www2.eecs.berkeley.edu/Pubs/TechRpts/1990/ERL-90-103.pdf#page=170) và [MIT, hệ bất đẳng thức hiệu](https://publications.csail.mit.edu/lcs/pubs/pdf/MIT-LCS-TR-486.pdf#page=17) là cơ sở của phần đường đi. Bản cài ở đây dùng độ dịch còn được phép làm trọng số không âm. Phần nhận diện đường chặn rồi chọn mảnh để gỡ là thiết kế thử của nhóm phân tích này.
- [CG:SHOP 2024, Shadoks](https://arxiv.org/html/2403.20123v1) tạo cụm cứng từ những cặp có đường biên hợp nhau rồi dịch chuyển và lấp phần trống. [Luo, Su & Lü](https://drops.dagstuhl.de/entities/document/10.4230/LIPIcs.SoCG.2024.86) dùng đổi mảnh và tách hình. Đề đó cho chọn một phần tập mảnh. Bài ở đây phải thu hồi đủ mọi chi tiết.
- [ROADEF/EURO 2018, thuật toán tìm kiếm giới hạn bộ nhớ](https://librallu.gitlab.io/pdfs/2020_roadef_challenge18.pdf) cho thấy cách mở rộng dần số lựa chọn và tác hại của tiêu chí tham lam để lại chi tiết khó ở cuối. Đây là cắt kính hình chữ nhật có ràng buộc riêng. Chỉ dùng ý tưởng điều phối tìm kiếm.

## 4. Nguồn cùng cuộc thi và kinh nghiệm sản xuất

[Kho dữ liệu chính thức](https://github.com/miqua2308/dataset-FinalHackathon) là mốc kiểm hình. Các repo công khai sau mô tả vòng loại. Không có căn cứ từ ba README để gán kết quả chung kết hay xếp hạng đội khác.

| Nguồn | Điều có thể giữ lại | Điều phải đổi khi vào chung kết |
|---|---|---|
| [minhkoytech](https://github.com/minhkoytech/it-hackathon-2026-nesting) | Dùng khối, Sparrow, checker và phương án dự phòng | Xét số lớp, khổ và phối cỡ, không dùng mục tiêu tối đa số bộ |
| [dpvinh30092005](https://github.com/dpvinh30092005/operis-ithackathon2026-fabric-nesting) | Bộ giải C++ có bước kiểm bố cục riêng | So lại trên cùng bộ kiểm chung kết |
| [VinhTg](https://github.com/VinhTg/xep-rap-song-song) | Sơ đồ lặp, tối ưu phần cuối | Khối lặp phải có vector cỡ và chiều dài thực, không ép lặp khi đơn có phần dư xấu |
| [Nhánh cũ của đội](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/8f2bfbce1a1a87e4e4a687fb02cc0d56e251afd2/docs/QUALIFICATION_TO_FINALS.md) | Giữ nghiệm, khởi động lại từ bố cục tốt, kiểm lỗi số học | Không mang giới hạn 120 giây, khe 1 mm, góc liên tục hay điểm vòng loại sang chung kết |

[Shapeshifter công bố](https://shapeshifter.com/resources.html) rằng họ thử nhiều cách phối cỡ và kết hợp tối ưu hình học với ràng buộc sản xuất. Bài học áp dụng được ngay là lưu nhiều sơ đồ hợp lệ để chọn theo **tổng vải trên cả đơn**. Chưa có cơ sở để khẳng định công thức nội bộ của họ hay dùng KPI thương mại để dự báo kết quả thi.

**Kết luận nghiên cứu.** Các kỹ thuật sinh cột, xếp rập và ép đồ thị đều có tiền lệ. Phần nên đánh giá ở đây là khi nào hai cột cùng có ích, khi nào đối xứng làm trùng lượt thử và khi nào một đường chặn chứng minh cần mở lại nhiều mảnh. Các kết luận đó có ví dụ và phép kiểm kèm theo. Không tuyên bố phát minh đầu tiên.
