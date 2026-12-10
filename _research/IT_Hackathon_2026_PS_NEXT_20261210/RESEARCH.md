# Hướng nghiên cứu trước proposal — khảo sát 10/12/2026

## Kết luận

Có thời gian để thử đóng góp thuật toán cụ thể và ML, nhưng chưa có bằng chứng phương án mới thắng. Ưu tiên: xây thư viện thao tác hình học tốt hơn, sau đó học chọn thao tác. Trước mắt đo dư địa chọn thuật toán từ 432 lượt evaluation cũ; đây là offline replay, không phải benchmark solver mới.

Không tuyên bố LNS, warm-start, RL chọn heuristic hoặc Polygon Transformer là ý tưởng mới. Các họ đó đã có prior art trực tiếp. Khoảng cần kiểm chứng của project là hiệu quả của một thiết kế cụ thể trên ràng buộc nhiều bộ hoàn chỉnh, khe 1 mm, không mirror và hard120.

## Các khả năng cần đối chiếu

| Mã | Khả năng | Từ khóa tìm kiếm |
|---|---|---|
| C1 | Polygon lõm, quay và khoảng cách hình học | irregular nesting, non-convex packing, rotational placement, no-fit polygon, separation |
| C2 | Tối đa bộ đầy đủ trên một tấm | complete kits, repeated sets, variable demand, single-bin feasibility, multiplicity |
| C3 | Khởi tạo lại/phá–sửa bố trí | destroy repair, large neighborhood, perturbation, partial solution, ruin recreate |
| C4 | Dùng thất bại hình học để chọn vùng sửa | blockers, residual pockets, failed insertion, conflict graph, overlap loss |
| C5 | Học chọn cấu hình/thao tác | algorithm selection, hyper-heuristic, contextual bandit, learned neighborhood, cost-sensitive ranking |
| C6 | Policy học trực tiếp hình học | Polygon Transformer, geometric encoder, PPO nesting, rotational DRL, vector geometry |
| C7 | Code/weights thực sự tải và chạy được | official implementation, checkpoint, CGAL wheel, license, inference configuration |
| C8 | Chấm công bằng đúng đề | fixed wall budget, preprocessing, complete sets, gap constraints, independent checker |

## Phạm vi tìm kiếm

- Engine/source: PackingSolver, Sparrow, SVGnest/Deepnest, libnest2d.
- Học thuật: LNS cho irregular bin packing; GeoNest; geometric RL/Polygon Transformer; Q-learning hyper-heuristic; hybrid rotational DRL.
- Dữ liệu/benchmark: ITHackathon, ESICUP; không chuyển trực tiếp điểm strip packing/bin packing/circular knapsack thành điểm cuộc thi.
- Cùng cuộc thi: các truy vấn `"ITHackathon" "PackingSolver"`, `"ITHackathon" "nesting" github`, `"IT Hackathon 2026" packing solver`; chưa xác minh được submission thuật toán cùng cuộc thi để xếp hạng. Không suy ra không có đối thủ.
- Hai truy vấn GeoNest + github/code chưa xác minh được official code. Không gọi paper-only là một implementation đã có thể chạy.
- Các nhóm blockchain/wallet trong checklist tổng quát không áp dụng cho bài hình học này; đối chiếu tương ứng là engine, GUI nesting, paper, benchmark và cùng cuộc thi.

## Ma trận các nguồn gần nhất

✓ = có bằng chứng tài liệu; ~ = mục tiêu/biến thể khác hoặc cần adapter; ? = chưa xác minh. Cột đúng đề chỉ ✓ cho kết quả project đã chấm.

| Nguồn | Phá–sửa/partial layout | Dẫn hướng hình học | Học policy | Code xác minh | Đã đo đúng đề hard120 |
|---|---|---|---|---|---|
| [PackingSolver](https://fontanf.github.io/packingsolver/internals/irregular/local_search.html) [doc/source] | ✓ local search/khởi tạo | ✓ | ? | ✓ project đã chạy commit pinned | ✓ qua adapter/controller |
| [Sparrow](https://github.com/JeroenGar/sparrow) [repo] | ~ search nesting; partial API chưa đối chiếu | ✓ | ? | ✓ source public; project có prototype | ~ đợt E2E budget khác |
| [SVGnest](https://github.com/Jack000/SVGnest), [Deepnest](https://github.com/Jack000/Deepnest) [repo] | ~ genetic/NFP | ✓ | ? | ✓ source public; chưa tích hợp đợt này | ? |
| [LNS irregular bin packing, 2026](https://doi.org/10.1016/j.ejor.2026.06.039) [paper] | ✓ | ✓ | ? | ? | ~ nhiều bin, quay giới hạn |
| [GeoNest, 30/09/2026](https://arxiv.org/abs/2609.38863) [preprint] | ✓ failure-aware neighborhoods | ✓ blockers/pockets | ✓ graph RL | ? chưa xác minh official code | ~ knapsack trong hình tròn |
| [Geometry-Aware RL / rl_nester, 09/06/2026](https://github.com/alehuger/rl_nester) [repo/preprint] | ~ di chuyển polygon trong layout | ✓ NFP/PoT | ✓ PPO | ✓ source/docs; weights/wheel chưa xác minh | ? cần adapter và kiểm nghiệm |
| [Q-learning hyper-heuristic](https://doi.org/10.1016/j.cor.2025.107279) [paper] | ✓ chọn low-level heuristic | ~ | ✓ Q-learning | ? | ~ open-dimension |

GeoNest đã mô tả chọn vùng sửa từ mảnh chèn thất bại và vật cản bằng graph RL. Do đó ý tưởng “học chọn vùng phá–sửa” đã có tiền lệ. Đây là nguồn gần nhất cho hướng heuristic + ML của project; khác mục tiêu/ràng buộc không tự chứng minh novelty.

rl_nester dùng môi trường Gym, biểu diễn polygon và PPO. Tài liệu yêu cầu Python 3.12, PyTorch 2.8 và CGAL wheel; model/data được dẫn sang Drive. Đã lấy docs, requirements, LICENSE MIT tại commit `fe29036dfbb6b0d693fa4fb97358baad25e48a8a`; chưa lấy/kiểm weights, chưa chạy inference. Không đưa claim chất lượng paper vào bảng điểm của project.

PackingSolver đã có perturbation, separator và warm start trong một số luồng upstream. Lớp Python warm trước đó chỉ truyền partial initial solution; nó chưa đóng băng các polygon còn lại. Nếu chỉ xóa bớt initial items rồi gọi engine cho mọi item di chuyển, phải gọi là khởi tạo có hướng dẫn; chưa được mô tả như fixed-neighborhood LNS.

## Ba giả thuyết đáng kiểm chứng

### H1. Phá–sửa theo mảnh thiếu để hoàn thành bộ

Với nghiệm n bộ, mục tiêu n+1 tạo lượng thiếu theo từng loại. Chọn mảnh khó đặt, lấy các vị trí ứng viên hợp lệ theo biên vải, xác định mảnh đang cản và ưu tiên sửa cụm vật cản nhỏ. So với xóa ngẫu nhiên cùng số mảnh, cùng seed, cùng repair engine và thời lượng.

Đợt đầu có thể dùng runner partial-layout sẵn có; phải ghi rõ mọi mảnh vẫn được engine dịch chuyển. Chỉ thử fixed items/can thiệp separator sau khi kiểm source pinned và có ablation riêng. Chưa có code/bench H1 ở giai đoạn này.

### H2. Bộ điều khiển nhận biết trạng thái tìm kiếm

Chọn tiếp tục, restart hay đổi target từ số bộ hiện có, khoảng cách đến cận diện tích, loss/overlap và tốc độ cải thiện, thời gian còn lại. Cần instrument engine để có loss đúng nghĩa; không thay bằng suy luận từ certificate cuối rồi gọi là trajectory.

### H3. Học chọn thao tác trên thư viện H1/H2

Bắt đầu với model nhỏ dự đoán lợi ích/chi phí của mỗi thao tác từ đặc trưng input và trạng thái hiện tại. So với luôn dùng current, cấu hình cố định tốt nhất trên training và luật thủ công. Nhãn từ kết quả checker/timing, không cần nhãn nghiệm tối ưu. Inference/feature extraction phải nằm trong hard120.

Nếu thư viện thao tác không có dư địa oracle đáng kể thì học chọn trong thư viện đó không giải quyết được chất lượng. Do vậy sàng lọc offline được làm trước việc tạo hàng trăm nhãn mới. Deep/RL chỉ mở sau khi pretrained assets, adapter và môi trường được kiểm chứng; không mặc định train from scratch trong 10 ngày.

## Đóng góp có thể trình bày và giới hạn

Chưa có gap toàn cầu được xác nhận. Có một bài toán thực nghiệm cụ thể: dưới cùng deadline và checker, các thao tác theo mảnh thiếu/vật cản và policy chọn thao tác có giảm WA ổn định hơn current không? Cần số liệu mới trước khi trả lời có.

Không dùng các câu: “đầu tiên dùng AI cho nesting”, “đầu tiên warm-start”, “engine gốc không nhìn hình học”, “RL chắc thắng heuristic”.

## Q&A cho team

- **Khác PackingSolver ở đâu?** Chỉ rõ source đã thay: adapter/controller, operator hoặc policy; engine upstream vẫn được ghi attribution. So với cùng binary và current đã mạnh.
- **Khác GeoNest ở đâu?** Ràng buộc complete kits, khe 1 mm, deadline và thiết kế operator/policy cụ thể; chưa khẳng định khác biệt đó đủ thành đóng góp khoa học.
- **Sao không lấy rl_nester chạy luôn?** Nên kiểm pretrained trước, nhưng phải kiểm wheel/weights, giới hạn góc, objective, no-mirror, gap và thời gian chuyển đổi; inference chạy được chưa đồng nghĩa output hợp lệ.

## Nguồn khác đã đối chiếu

- [Hybrid rotational DRL, 2025](https://doi.org/10.1007/s10845-025-02620-6).
- [ESICUP irregular datasets](https://github.com/ESICUP/datasets/blob/main/2d_irregular/README.md).
- [libnest2d](https://github.com/tamasmeszaros/libnest2d).
- [Sequential feasibility / warm start upstream](https://fontanf.github.io/packingsolver/internals/generic_algorithms/sequential_feasibility.html).

Khảo sát này xác minh các nguồn gần nhất, không bảo đảm bao phủ mọi công bố/submission. Trang docs upstream hiện hành có thể khác commit b8653b9; triển khai phải dùng source pinned để quyết định API thực có.
