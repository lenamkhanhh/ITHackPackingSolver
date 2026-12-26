# Nghiên cứu phục vụ vòng chung kết

Đọc tiếp [ma trận tính năng và 5 thí nghiệm từ nguồn thực tế](FIELD_NOTES.md) và [bản đồ mã vòng loại, cách đo trên 66 dòng cũ](QUALIFICATION_TO_FINALS.md).

[Kiến trúc](ARCHITECTURE.md) · [Thí nghiệm](BIG_JUMP.md) · [Giao việc](CODEX.md)

Đọc theo ba câu hỏi. Chia đơn ra sao để không dư một cỡ? Cách nào xếp ngắn hơn khi đã biết cỡ? Nếu máy chỉ còn vài giây thì nên cải thiện sơ đồ nào? Ngày rà soát 26/12/2026. Đây là tập nguồn công khai có liên quan trực tiếp. Tài liệu bán hàng mô tả tính năng, các bài chỉ có tóm tắt được dùng ở mức ý tưởng. Không có căn cứ suy ra thuật toán nội bộ của nhà cung cấp từ ảnh màn hình.

## 1. Bài gần nhất là lập kế hoạch cắt kèm giác sơ đồ

| Nguồn | Điều rút ra cho BOLT | Cách kiểm |
|---|---|---|
| [M’Hallah và Bouziri, COP và bố trí trên bàn](https://onlinelibrary.wiley.com/doi/abs/10.1111/itor.12104) | Quyết định nhóm cỡ, số lớp và phần chiều dài tương tác với nhau. Sai số ước lượng chiều dài có thể đổi kế hoạch thắng. | Cố định thư viện bố cục, so kế hoạch chọn theo ước lượng và theo số đo. |
| [MILP theo thứ tự ưu tiên](https://onlinelibrary.wiley.com/doi/10.1111/itor.70286) · [tối ưu phối cỡ](https://doi.org/10.1007/s00170-019-04866-w) | Tách mục tiêu chính và chi phí vận hành. | Báo mét vải trước, rồi số bàn và số sơ đồ. Chỉ dùng ưu tiên phụ đúng quy tắc đề. |
| [Thuật toán di truyền lai](https://pure.ku.edu.kw/ar/publications/a-hybrid-genetic-algorithm-for-the-cut-order-planning-problem/) · [tối ưu bầy đàn](https://www.sciencedirect.com/science/article/pii/S1568494622002836) | Tạo nhiều phương án chia đơn, sửa phần còn thiếu bằng bộ giải nguyên. | Đếm số kế hoạch đủ đơn khác nhau trên cùng số lần gọi bộ xếp. Chỉ mở hướng này nếu tìm lân cận đơn giản đã chững. |
| [SCIP Book, cutting stock](https://scipbook.readthedocs.io/en/latest/bpp.html) | Dùng giá trị đối ngẫu để biết cỡ nào đang khiến đơn tốn vải. | Sinh tỷ lệ mới có khả năng thay cột đắt, đo lại trước khi nhận. |
| [SciPy MILP](https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.milp.html) · [OR-Tools CP-SAT](https://developers.google.com/optimization/cp/cp_solver) | Phân biệt hết giờ, vô nghiệm, có nghiệm và đã chứng minh tối ưu. | Log trạng thái và khoảng cách đến cận. Với CP-SAT cần quy đổi sang số nguyên và giữ đơn vị nhất quán. |

Bài cutting stock cổ điển thường đã biết chi phí một mẫu cắt. Ở đây để biết chi phí phải chạy bộ xếp hình học. Vì vậy mô hình chọn cột chỉ là một phần của lời giải. Cận của mô hình dùng một số cột cũng chưa phải cận toàn cục của bài hình học.

## 2. Hình học và mã nguồn

| Đọc gì | Học gì | Giới hạn chuyển sang đề |
|---|---|---|
| [Sparrow, bài báo](https://arxiv.org/abs/2509.13329) · [mã Rust](https://github.com/JeroenGar/sparrow) · [Spyrrow](https://pypi.org/project/spyrrow/0.10.0/) | Tìm bố cục khả thi trên dải rồi thu ngắn chiều dài. Đo đường cải thiện theo thời gian. | Có thể khác API giữa bản Rust và bản Python đã khóa. Xác minh hỗ trợ nghiệm đầu trước khi viết lại engine. |
| [Jagua-rs](https://github.com/JeroenGar/jagua-rs) · [bài kiểm va chạm](https://arxiv.org/abs/2508.08341) | Lọc nhanh các cặp xa nhau, dành phép kiểm chính xác cho vùng có thể chạm. | Dù bộ lọc nhanh trả kết quả gì, phải kiểm lại đa giác gốc bằng checker độc lập. |
| [SVGnest](https://github.com/Jack000/SVGnest) · [libnest2d](https://github.com/tamasmeszaros/libnest2d) | No-fit polygon biểu diễn miền đặt làm hai mảnh chồng nhau. Thử sát biên miền đó để hai đường cong ăn khớp. | Khóa hướng theo chế độ và xử lý khe rất nhỏ. Cache theo hình, góc và dung sai. |
| [PackingSolver](https://github.com/fontanf/packingsolver) | Đối chứng cho một sơ đồ có thành phần cố định, thử thứ tự đặt mảnh. | Đo cả chuyển đổi định dạng. Không dùng độ phủ vòng loại làm mốc cho bài đơn hàng. |
| [ESICUP](https://github.com/ESICUP/datasets) · [GarmentCode-Nesting](https://github.com/fittedgenes/GarmentCode-Nesting) | Bổ sung rập may có quan hệ hình học thật để kiểm khả năng khái quát. | Chia theo mẫu gốc trước khi tạo cỡ. Đơn tự sinh phải ghi rõ và báo tách khỏi 10 mẫu chính thức. |
| [Beta Cutting Room](https://github.com/sohitqwer-del/beta-cutting-room) · [mô tả tính năng](https://github.com/sohitqwer-del/beta-cutting-room/blob/main/marker/docs/FEATURES.md) | Tham khảo luồng từ đơn, sơ đồ, hàng đợi đến quản lý bó cắt, giữ phương án hợp lệ trong lúc tối ưu. | Kiểm từng tính năng bằng ví dụ của đội. Tài liệu repo không chứng minh hiệu suất. |

## 3. Cuộc thi và đối chứng

- **Cùng cuộc thi.** [Minh](https://github.com/minhkoytech/it-hackathon-2026-nesting), [Operis](https://github.com/dpvinh30092005/operis-ithackathon2026-fabric-nesting) và [nhánh nghiên cứu của Vinh](https://github.com/VinhTg/xep-rap-song-song) là mốc để xem cách dựng khối, tìm ô lặp, kiểm nghiệm và dự phòng. Đọc lại [lịch sử BOLT](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/0b1619c513c4eea7411e2758d5acc3956b2c23f5/README.md) trước khi lặp thí nghiệm. Ở chung kết, ô lặp phải khớp cả số lượng từng cỡ. Không nhập mã đối thủ vào bản nộp.
- **[CG:SHOP 2024, Shadoks](https://pageperso.lis-lab.fr/~guilherme.fonseca/CGSHOP24.pdf) và [công cụ chấm](https://github.com/CG-SHOP/pyutils24).** Ghép cụm và tháo vài mảnh quanh chỗ hẹp để đặt lại. Bài đó có thể chọn một phần vật thể. Ở đây thiếu một mảnh làm sai đơn nên chỉ nhận thao tác đã đặt lại đủ.
- **[Santa 2025](https://www.kaggle.com/competitions/santa-2025/writeups/1st-place-genetic-algorithm-and-gpu-relaxation) và [mã tham khảo](https://github.com/jcottaar/packing).** Giữ nhiều bố cục khác nhau rồi cải thiện cục bộ. Cây giống nhau trong khung vuông khác rập nhiều cỡ trên dải. Thử đa dạng hóa bằng tiếp xúc giữa các mảnh trước khi đầu tư GPU.
- **[ROADEF/EURO 2018](https://roadef.org/challenge/2018/en/).** Cắt kính với ràng buộc sản xuất. Học cách mô hình hóa tính khả thi và kiểm độc lập. Không thêm luật cắt thẳng của kính vào rập vải.

## 4. Công ty đang bán quy trình gì?

| Nguồn hãng | Công việc người dùng nhìn thấy | Có thể đưa vào demo |
|---|---|---|
| [ShapeShifter / Prophet](https://www.shapeshifter.com/platform) | So các kịch bản kế hoạch và sơ đồ theo vải, thời gian, chi phí. | Đặt ba phương án cạnh nhau, giải thích chênh lệch bằng mét vải và số bàn. |
| [Optitex CutPlan](https://optitex.com/products/cutplan/) | Phối cỡ, lập kế hoạch theo tài nguyên vải. | Đổi số lớp tối đa và hiện ngay số bàn cần dùng. |
| [Gerber AccuPlan](https://www.lectra.com/en/library/gerber-accuplan) · [Lectra và Sông Hồng](https://www.lectra.com/sites/default/files/2022-10/customer-story-song-hong-en.pdf) | Nối lập kế hoạch với công việc phòng cắt. | Xuất phiếu cho từng bàn, đánh dấu số lớp, chiều dài và số bộ mỗi cỡ. |
| [Coats Digital FastReactFabric](https://www.coatsdigital.com/en/manufacturer/fastreactfabric/) · [Epyllion](https://www.coatsdigital.com/en/testimonial/epyllion-group-fastreactfabric/) | Theo dõi từ định mức tới tiêu hao thực. | Giữ hai cột dự kiến và đã xếp. Chưa có số đo từ xưởng thì không gọi là lượng tiêu hao thực tế. |

Quy trình có thể minh họa ngay là nhận đơn → kiểm khổ và chiều vải → chọn tỷ lệ và số lớp → giác sơ đồ → kiểm và chỉnh tay → xuất kế hoạch cắt. Các yếu tố cây vải, lô màu, co rút và lỗi vải cần dữ liệu riêng. Không tự thêm vào luật chấm.

## 5. Ghi nhận từ người thực hành

[Online Clothing Study về chia đơn](https://onlineclothingstudy.com/cut-order-planning-making-economical/) và [tổng quan phòng cắt](https://onlineclothingstudy.com/cutting-room-overview/) giúp phân biệt một sơ đồ với nhiều lần trải. [Hướng dẫn của Lectra](https://www.lectra.com/en/library/your-7-steps-roadmap-to-reduce-material-waste-in-your-fashion-cutting-room) gợi ý đo hao hụt theo công đoạn. Dùng khi giải thích lợi ích vận hành.

[Thảo luận về canh sợi](https://www.reddit.com/r/sewing/comments/1qz93bn/) và [bố trí rập](https://www.reddit.com/r/sewhelp/comments/waraes/) gợi ý làm ví dụ cùng một đơn nhưng đổi chiều vải. [Deepnest issue 191](https://github.com/Jack000/Deepnest/issues/191) gợi ý test hốc và miền trống. Đây là nguồn ý tưởng kiểm thử, không dùng để ước lượng phần trăm cải thiện.

## 6. Tìm tiếp có trọng tâm

Tìm theo cụm `cut order planning marker length prediction`, `lay planning size ratio integer programming`, `integrated marker making spreading`, `irregular strip packing limited rotations`, `no fit polygon interlocking garment`, `cutting stock pricing with expensive columns`, `sơ đồ ghép cỡ bàn trải giác sơ đồ tự động`, `服装排料 裁床 分床 优化`. Mỗi nguồn mới cần ghi đầu vào, mục tiêu, phép xoay, phần có mã, giấy phép và đối chứng có thể thực hiện. Ưu tiên bằng chứng cùng loại đơn, giới hạn máy và thước đo. Không suy ra tính mới từ việc chưa tìm thấy một repo trùng hoàn toàn.
