# Đối chiếu phần mềm xưởng, nghiên cứu và kinh nghiệm người dùng

[Danh mục nghiên cứu, repo và cuộc thi](RESEARCH.md) · [Chuyển thuật toán vòng loại](QUALIFICATION_TO_FINALS.md) · [Thiết kế thử nghiệm](BIG_JUMP.md)

Rà soát ngày 26/12/2026. Có ba cách làm sát với BOLT. Gerber dùng nhiều tỷ lệ để ước lượng độ phủ. Fraunhofer cho phép chọn giữa ước lượng và gọi bộ xếp thật. ShapeShifter cho người dùng lựa chọn giữa nhiều kịch bản. Đội nên chứng minh mỗi giây tính thêm giúp giảm bao nhiêu mét và vì sao kế hoạch vẫn đủ đơn. Không tuyên bố mình là đội đầu tiên kết hợp lập kế hoạch và giác sơ đồ.

## 1. Đối chiếu từng khả năng

✓ có mô tả trực tiếp, ~ có một phần hoặc chỉ có bằng chứng ở mức tính năng, ? chưa xác minh. Dấu ? không có nghĩa sản phẩm thiếu tính năng. Cột “đo lại” yêu cầu có bằng chứng dùng số đo hình học để hỗ trợ chọn kế hoạch.

| Hệ thống và loại nguồn | Chia đơn theo cỡ | Giác hình | Đo lại | So kịch bản | Điều cần học |
|---|:---:|:---:|:---:|:---:|---|
| [Gerber AccuPlan, bài hướng dẫn 3](https://help.gerbertechnology.com/AccuPlan/Lesson_3.htm) | ✓ | ✓ | ✓ | ~ | Chạy nháp vài tỷ lệ cỡ, so mức sử dụng vải trước khi lập kế hoạch. |
| [Fraunhofer SCAI CutPlanner, tài liệu kỹ thuật tr. 1–2](https://www.scai.fraunhofer.de/content/dam/scai/de/documents/Mediathek/Produktblaetter/OPT_CUTPLANNER_AutomaticCutOrderPlanningInTextileIndustry_EN.pdf) | ✓ | ✓ | ✓ | ~ | Phối hợp quy hoạch tuyến tính, tìm kiếm lân cận và bộ giác để định giá. Từ “exact” ở đây chỉ cách đo mức dùng vải bằng bộ giác, chưa phải chứng minh tối ưu toàn cục. |
| [ShapeShifter Prophet, hãng](https://www.shapeshifter.com/platform) | ✓ | ✓ | ? | ✓ | Nhiều cặp kế hoạch và sơ đồ, chọn theo mục tiêu vận hành. Hãng không công bố đủ chi tiết ở trang này để xác định thuật toán lõi. |
| [Optitex CutPlan](https://optitex.com/products/cutplan/) và [Marker](https://optitex.com/products/marker/), hãng | ✓ | ✓ | ? | ~ | Tách quản lý đơn và bộ xếp. Giao diện cần giữ liên kết giữa kế hoạch và tọa độ. |
| [Richpeace, hệ thống CAD tích hợp](https://www.richpeace.cn/index.php?c=show&id=311), hãng | ✓ | ✓ | ? | ? | Theo luồng từ mẫu, nhảy cỡ, tính vải, phân bàn đến giác. Trong đề, rập từng cỡ đã có sẵn. |
| [Nghiên cứu Việt Nam về lập tác nghiệp cắt](https://ojs.huit.edu.vn/index.php/dai-hoc-cong-thuong/article/download/38/35/142), bài báo | ✓ | ? | ? | ~ | Lập bảng tỷ lệ, định mức và thống kê bàn cắt. Thích hợp để thiết kế màn hình cho người vận hành. |
| [BOLT, mã hiện tại](../finals_core/pipeline.py) | ✓ | ✓ | ✓ | ~ | Cần chứng minh các lựa chọn trên web là phương án Python đã kiểm độc lập và thực sự khác nhau. |

## 2. Chuyển nguồn thành thí nghiệm

**A. Chạy nháp theo nhóm cỡ, phiên 03 + 04.** Gerber cho thử các tỷ lệ khác nhau rồi lấy mức sử dụng vải để hỗ trợ lập kế hoạch. Thử một mẫu gần tỷ lệ đơn, một mẫu phối cỡ lớn với nhỏ, một mẫu có số mảnh vừa sức và một mẫu nhằm giải số dư. Loại trùng. Đo sai số chiều dài dự báo theo số mảnh, mode và số bộ. Dùng một phần ngân sách J1 sẵn có. So với chọn ngẫu nhiên cùng số lượt đo. Nếu dự báo tốt hơn nhưng tổng vải cuối không giảm thì chưa đủ lý do dùng.

**B. Mua thông tin khi nó có thể đổi quyết định, phiên 04 + 08.** Từ hai cách định giá của CutPlanner, thử giải hai phiên bản chi phí cho cột chưa đo, một thấp và một cao theo sai số lịch sử cùng nhóm. Nếu hai lần chọn khác nhau, ưu tiên xếp cột có số lớp lớn và chênh dự báo lớn ở phần khác biệt. Nếu giống nhau thì dành giờ cho rút ngắn sơ đồ chủ lực. Hai mô hình giống kết quả không chứng minh tối ưu. Đo số giây MILP, số lần đổi kế hoạch sau đo, số mét tiết kiệm so với J2.

**C. Duy trì nhiều phương án có ích, phiên 01 + 06 + 10.** Theo cách Prophet cho chọn giữa các ưu tiên, giữ ba ứng viên nếu có, gồm ít vải, ít bàn và ít sơ đồ. Chuẩn hóa theo tỷ lệ cỡ, số lớp, cách phân bàn và dấu vết bố cục. Không tính đổi ID là kế hoạch mới. Hiện chênh lệch mét vải nếu người dùng muốn giảm số bàn. Khi chấm thi dùng đúng tiêu chí đề và kiểm lại toàn đơn.

**D. Giảm thời gian tìm tiếp xúc, phiên 09.** [Coordinate descent trên hình raster](https://arxiv.org/abs/2104.04525) và [guided local search giảm chồng lấn](https://onlinelibrary.wiley.com/doi/10.1111/j.1475-3995.2009.00707.x) gợi ý cách thử dịch theo từng trục và ưu tiên cặp va chạm lặp lại. Chỉ dùng lưới để chọn điểm thử. Kiểm trên đa giác thật, giữ hướng và mảnh khóa. Bắt đầu với cửa sổ ở cuối dải. So cùng thời gian với SLP và giải từ đầu. Không xuất trạng thái trung gian còn giao nhau.

**E. Đối chứng lập kế hoạch, phiên 02 + 08.** [Nghiên cứu tối ưu bằng thuật toán di truyền](https://www.sciencedirect.com/science/article/abs/pii/S092552730800087X) và [công cụ MILP cho xưởng nhỏ](https://www.inderscience.com/info/inarticle.php?artid=120314) là hai nhóm cách tiếp cận tham khảo. Trước khi viết thuật toán di truyền, cố định cùng kho sơ đồ đã đo rồi so ghép tham lam, đổi hai tỷ lệ J4 và MILP. Nếu cả ba cho gần như cùng F, điểm nghẽn nhiều khả năng ở chất lượng kho hoặc hình học. Nếu MILP còn cải thiện nhiều nhưng hết giờ, ưu tiên cách tạo phương án đủ đơn sớm.

## 3. Blog và diễn đàn dùng để tìm tình huống dễ sai

| Nguồn | Chuyển thành ca kiểm |
|---|---|
| [Công Nghệ May, hướng giác theo chi tiết và theo bộ](https://www.congnghemay.info/2016/07/thu-thuat-giac-so-do-tu-dong-gerber-accunest/) | Hai chi tiết cùng bộ bị đặt ngược nhau. Cho phép trong chế độ tự do khi phù hợp góc chỉ định, từ chối ở chế độ theo bộ. Không bê nghiêng canh từ quy trình xưởng vào đề. |
| [Công Nghệ May, ghép nối sơ đồ](https://www.congnghemay.info/2015/05/cach-ghep-noi-so-do-trong-accumark-easy-marking/) | Ghép hai sơ đồ cùng khổ, kiểm lại lớp và số lượng. Không nối cơ học sơ đồ 60 lớp với 10 lớp rồi nhân cả hai lên 60. Có thể ghép phần chung 10 lớp, giữ phần dư 50 lớp nếu còn hợp lệ. |
| [Bài phân tích CAD trên một mẫu áo nữ](https://www.fx361.com/page/2021/0521/13339221.shtml) | Tách ảnh hưởng của số lượng và phối cỡ. Trong cùng một đơn bắt buộc giữ nguyên W. Không suy rộng từ một mẫu áo sang mọi đơn. |
| [Người làm sản phẩm EzyPattern trên r/PatternDrafting](https://www.reddit.com/r/PatternDrafting/comments/1yi7rww/im_a_garment_production_manager_in_korea_i_made_a/) | Cho người chưa biết thuật toán tìm khổ, tổng dài, độ phủ và định mức mỗi sản phẩm. Đây là bài của người xây công cụ, chưa phải đánh giá độc lập. |
| [Sparrow discussion 102](https://github.com/JeroenGar/sparrow/discussions/102) và [issue 124](https://github.com/JeroenGar/sparrow/issues/124) | Phân biệt định dạng chuyển đổi instance với khả năng dùng lại nghiệm. Đã kiểm [API bản cài](QUALIFICATION_TO_FINALS.md) để tránh suy từ yêu cầu tính năng sang khả năng thực tế. |
| [FittedGenes, chạy nesting](https://github.com/fittedgenes/GarmentCode-Nesting/blob/main/docs/Running_nesting.md) và [tạo dữ liệu](https://github.com/fittedgenes/GarmentCode-Nesting/blob/main/docs/Running_data_generation.md) | Dùng rập đa dạng làm ca bổ sung. Không cho bộ giải cắt đôi mảnh hoặc thay tỷ lệ rập gốc để tăng điểm. |

## 4. Câu hỏi phản biện

**So với Prophet thì có gì đáng xem?** Cùng giải bài chọn kế hoạch và sơ đồ. Demo BOLT nên cho thấy đổi giới hạn lớp ảnh hưởng gì đến số bàn, vì sao phương án được chọn tiết kiệm vải và file nào chứng minh đủ từng cỡ. Chưa có đối chứng cùng đơn và máy để so tốc độ hay chất lượng với Prophet.

**AccuPlan đã có chạy nháp, đội làm gì tiếp?** Thử lấy sai số đo được để quyết định nên xếp thêm tỷ lệ mới hay rút ngắn sơ đồ có nhiều lớp. Chỉ gọi đó là cải tiến khi đo được lợi ích trên cùng hạn giờ.

**So với CutPlanner thì cách nào tốt hơn?** Không có số đối đầu. Dùng hai đối chứng nội bộ, chọn theo chiều dài ước tính và chọn lại sau khi xếp thật. Giữ cùng đầu vào, thời gian và checker. Báo cả ca xấu nhất.

## 5. Phạm vi và việc còn mở

Đã tra theo thuật ngữ tiếng Anh, Việt và Trung về marker making, cut order planning, size ratio, trải vải, ghép sơ đồ, 分床 và 排料. Tìm lại repo công khai cùng cuộc thi bằng `"IT Hackathon 2026" PPJ nesting` và `"IT Hackathon 2026" marker_id spreads giác sơ đồ`. Chưa xác minh được bản chung kết của đối thủ chạy đúng hợp đồng mới. Ba repo cùng cuộc thi trong [danh mục](RESEARCH.md) chỉ là tham chiếu vòng trước. Chưa kiểm được nguồn riêng, diễn đàn cần đăng nhập, mã thương mại hay toàn văn mọi bài. Không dùng số quảng cáo làm mốc benchmark.

Điểm còn thiếu có thể kiểm bằng demo là từ đơn trên web tới JSON Python được chấm lại. Bằng chứng hiện có mạnh nhất cho vấn đề này là đường gọi trong repo. Phần tiết kiệm do tái sử dụng sơ đồ mới có bằng chứng từ số đo lịch sử, cần benchmark ghép cặp trước khi chốt.
