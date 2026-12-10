# Tối ưu PackingSolver cho bộ bài xếp đủ kit

Ngày tra cứu: 10/12/2026. Phạm vi: các cách dùng/tinh chỉnh PackingSolver native có thể kiểm chứng với checker giữ nguyên và hard wall 120s. Không tuyên bố thuật toán mới hoặc SOTA mới.

## Kết luận để chọn cách thử

Hai controller trước chỉ thay cách chọn số bộ và chia thời gian, chưa can thiệp cấu hình native. Lần này thử trực tiếp mục tiêu tìm kiếm, họ thuật toán và mức đơn giản hóa hình; đồng thời có một phương án giữ nguyên bốn lượt reference rồi dùng phần thời gian còn lại để tìm thêm. Nghiệm luôn là tọa độ của hình gốc, không đổi khe 1mm hay checker.

Binary cũ đã là đúng binary Windows của release hiện tại: SHA256 `eb927e319e42c91bcbe7d92cd9c6934a28adad767c98e5622870ed52b7d827af`. Đã tải release chính thức vào thư mục sources, xác nhận digest zip và SHA của exe trong zip trùng exe cũ. Không thay binary. Release target/nguồn được khóa tại commit `b8653b9db56aaf2193118f9ca7dedf0b52f0399c`. Các file nguồn được tải có URL và SHA riêng tại `sources/source_manifest.json`; bằng chứng binary tại `sources/binary_provenance.json`.

Nguồn chính: [repository](https://github.com/fontanf/packingsolver), [release](https://github.com/fontanf/packingsolver/releases/tag/latest), [mã CLI đã khóa](https://github.com/fontanf/packingsolver/blob/b8653b9db56aaf2193118f9ca7dedf0b52f0399c/src/irregular/main.cpp), [chọn thuật toán trong nguồn đã khóa](https://github.com/fontanf/packingsolver/blob/b8653b9db56aaf2193118f9ca7dedf0b52f0399c/src/irregular/optimize.cpp).

## Ma trận các hướng tối ưu

| Hướng | Cơ chế và cơ sở | Áp dụng/giới hạn trong đợt này |
|---|---|---|
| Feasibility thay open-dimension-x | Với N cố định chỉ cần tìm một layout đủ N; thu ngắn strip hơn nữa không tăng điểm nếu N không đổi | Thử native objective `feasibility`; không nhầm một lần tìm thất bại với chứng minh bất khả thi |
| Tree search thuần | Tách tác động của constructive beam search khỏi portfolio tự chọn | `--use-tree-search 1` chọn ít nhất một thuật toán rõ ràng, tránh hiểu nhầm rằng mọi flag 0 sẽ tắt automatic selection |
| Hình xấp xỉ chính xác sớm hơn | Tree search dùng polygon bao ngoài, có thể làm mất chỗ ở target sát biên | Thử initial ratio 1%, floor 0,05%, factor 0,5 thay 10%/0,5%/0,75 mặc định; và một cấu hình ratio 0. Checker/khe không thay đổi |
| Local search trực tiếp | Tách/phá bố cục rồi sửa overlap; có thể tận dụng khoảng trống phía sau front mà constructive search bỏ qua | Thử direct-trigonometry engine riêng. Mặc định đã chạy engine này trong trường hợp một bin, nên không coi việc chỉ bật nó là tính năng mới |
| Periodic packing | Tìm cell một/hai hình và lattice lặp, phù hợp số bản sao lớn | Thử riêng; cơ chế tự chọn đã có thể chọn nó. Không giả định mọi input nhiều bản sao đều tốt hơn khi ép lattice |
| Maximal spaces | Theo dõi vùng trống thay vì chỉ đi theo một front | Thử `--use-tree-search-maximal-spaces 1`; objective feasibility để tránh chuỗi co strip không cần cho score |
| Tăng thời gian ở frontier | Một lượt 24s không tìm được chưa có nghĩa target bất khả thi | Controller research dùng prior mật độ của reference, tối đa 8 lượt; hai lượt đầu tối đa 24s, các lượt sau tối đa 48s trong phần thời gian còn lại |
| Giữ incumbent reference rồi tìm thêm | Hạn chế rủi ro do thay hẳn chính sách có sẵn | Chạy đúng reference cũ, rồi thử N_best+1 trong thời gian còn lại; tối đa 2 lượt bổ sung, chừa 8s. Không đọc sẵn output reference của benchmark khác |
| Non-anytime/deterministic beam | Queue size cố định có thể hữu ích khi cần giới hạn effort hoặc tái lập theo số node | Không trộn các `not-anytime-*` flag vào anytime rồi gọi là đã tinh chỉnh queue. Chưa chọn làm ứng viên chính trong đợt này |
| Thêm góc quay rời rạc | Tree search continuous thực tế chọn một tập ứng viên hữu hạn từ cạnh/hull | Nhiều góc hơn làm tăng nhánh; không có cơ sở coi grid góc đều luôn tốt hơn các góc hình học. Giữ 0–360° trong adapter và không thu hẹp miền hợp lệ của đề |
| Warm start/caching giữa các lần N | Có thể tái dùng layout và preprocessing khi tăng số bản sao | CLI đã kiểm tra không có `--initial-solution`; chưa tự nhận đã warm-start. Sequential feasibility/local search có warm start nội bộ nhưng không đồng nghĩa adapter Python truyền được nghiệm qua các process |
| LP/NLP/black-box separation | Các engine sửa layout khác với direct trigonometry | NLP/black-box yêu cầu Knitro theo nguồn; global NLP yêu cầu SCIP. Không thêm dependency thương mại hay gọi thử một flag rồi suy rằng engine đã chạy |
| Column generation/value correction/dichotomic | Phân rã bài nhiều bin thành các subproblem | Nguồn disable chúng khi chỉ có một bin; không dùng các tên thuật toán này như một chỉnh sửa hiệu quả cho bài một tấm vải |
| Knapsack profit | Có thể tối đa diện tích các miếng được chọn | Không tương đương tối đa kit hoàn chỉnh: thiếu một loại làm hỏng kit. Không thay mục tiêu cuộc thi bằng tổng diện tích miếng đơn lẻ |

Các mô tả họ thuật toán được đối chiếu với [solver internals](https://fontanf.github.io/packingsolver/internals/overview.html), [objectives](https://fontanf.github.io/packingsolver/objectives.html), [algorithm selection](https://fontanf.github.io/packingsolver/internals/algorithm_selection.html), [local search](https://fontanf.github.io/packingsolver/internals/irregular/local_search.html), [periodic tree search](https://fontanf.github.io/packingsolver/internals/irregular/tree_search_periodic_packing.html), [maximal-spaces tree search](https://fontanf.github.io/packingsolver/internals/irregular/tree_search_maximal_spaces.html). Thông số cụ thể lấy từ nguồn pinned dưới đây, không suy từ tên flag.

## Những chi tiết ảnh hưởng trực tiếp tới thử nghiệm

Tree search mặc định bắt đầu beam queue 1, tăng queue qua các lần tìm và giảm độ đơn giản hóa. Hình đơn giản hóa bao ngoài hình đã tính spacing; vì thế một layout của chúng có thể dùng cho hình gốc, còn ngược lại chưa chắc đúng. Bắt đầu ở ratio nhỏ hơn có thể tăng chất lượng sớm nhưng cũng làm preprocessing và mỗi node đắt hơn. Ratio 0 không đồng nghĩa engine chính xác toàn cục: góc ứng viên, beam pruning và wall-time vẫn giới hạn tìm kiếm.

Tree search dùng skyline/front nên có thể bỏ lỡ khoảng trống đã đi qua. Local search thao tác trên layout đầy đủ và sửa vi phạm, là cơ chế khác đáng thử cho hình lõm. Các thuật toán được bật cùng nhau có thể chạy đồng thời; trong hạn ba logical CPU, thêm engine có thể chia nhỏ tài nguyên thay vì tự động cải thiện kết quả.

Nguồn: [tree search](https://fontanf.github.io/packingsolver/internals/irregular/tree_search.html), [tree_search.cpp pinned](https://github.com/fontanf/packingsolver/blob/b8653b9db56aaf2193118f9ca7dedf0b52f0399c/src/irregular/tree_search.cpp), [tham số pinned](https://github.com/fontanf/packingsolver/blob/b8653b9db56aaf2193118f9ca7dedf0b52f0399c/include/packingsolver/irregular/optimize.hpp).

Trong chế độ tự chọn, các thuật toán cấp nhiều bin bị tắt với một bin; local search direct trigonometry đã nằm trong lựa chọn mặc định của các objective liên quan. Vì vậy cần tách engine rõ ràng để biết đang thay đổi cái gì. Một số mô tả comment trong header và tài liệu không hoàn toàn cùng mức cập nhật; khi cần biết hành vi thực thi, dùng nhánh điều kiện ở `optimize.cpp` pinned và log native thực tế.

Sequential feasibility có warm start qua các subproblem bị co không gian. Đây là warm start bên trong engine, khác với giữ output JSON của một process rồi truyền sang process sau; CLI trong release pinned không expose đường truyền đó. [Sequential feasibility](https://fontanf.github.io/packingsolver/internals/generic_algorithms/sequential_feasibility.html), [nguồn pinned](https://github.com/fontanf/packingsolver/blob/b8653b9db56aaf2193118f9ca7dedf0b52f0399c/src/irregular/sequential_feasibility.cpp).

## Giao thức thử và cách giới hạn kết luận

- Giữ đúng 40 input, SHA input, checker, binary và core sửa khe/biên của đợt trước. 4 ca development dùng cho sàng lọc/chọn ứng viên; 36 ca còn lại dùng đối chứng đã khóa. Tất cả đã được xem trong đợt trước, nên đây là tuning/replication trên bộ benchmark hiện tại, không phải holdout chưa thấy.
- Sàng lọc 9 native profile ở target reference+1, mỗi probe giới hạn native 24s; thêm probe ở đúng reference n để đo khả năng tìm lại mức đã biết. Các probe không được đưa vào bảng so sánh 120s như những run tương đương full-budget.
- Sau screening, chạy reference và hai controller mới trên 4 development, tất cả hard wall 120s. Chọn ứng viên theo quy tắc đã ghi trong plan/follow-up trước khi xem kết quả 36 evaluation. Không thêm cấu hình sau khi xem evaluation.
- Chạy lại reference và ứng viên trên đủ 40 input, root seed 42 và đúng cùng CPU group cho từng cặp. Hai phương án chạy lần lượt, thứ tự cân bằng trong từng group. Không lấy kết quả reference cũ làm điểm đối chứng mới.
- Chạy thêm 8 cặp với root seed 314159 được chọn trước, không trùng chuỗi seed 42–49. Đây là kiểm tra độ nhạy theo seed, không biến 8 ca thành 8 hình học mới.
- Chỉ gọi là thắng ổn định trong mẫu đo nếu không có invalid/timeout, tổng WA giảm ở cả 36 evaluation và 8 ca đổi seed, số ca tăng nhiều hơn giảm ở cả hai, và không quá 3 ca giảm trong 36 evaluation. Nếu không đạt, báo thẳng không đạt.

Tham số thay đổi ảnh hưởng thí nghiệm đều được ghi: native profile, objective, approximation ratio, số/lượng thời gian của các lượt và root seed thứ hai. Không có train ML/DL, không chỉnh checker, không nới epsilon và không thay geometry gốc để lấy điểm. Các log/certificate/result và freeze SHA được giữ lại. Bộ 1000 file chưa có nhãn tối ưu, nên không dùng cận diện tích làm ground truth.

## Nguồn đã lưu và attribution

`sources/packingsolver/` chứa bản sao các file cần đọc từ commit pinned, kèm LICENSE MIT của PackingSolver. Adapter tái dùng helper hình học/crop của pipeline cũ, không viết lại engine và không sao chép thuật toán nguồn vào checker. `sources/release.json`, `commit.json`, `tree.json`, `native_help.txt` và `binary_provenance.json` cho phép kiểm tra lại nguồn/tính tương thích; tag latest có thể đổi nên không dùng riêng URL latest làm định danh tái lập.

## Kết quả screening trước benchmark đủ 120s

Screen target reference+1: cả 36 probe (9 cấu hình ×4 input) chưa tìm được target trong 24s. Đây là kết quả âm có giữ lại; không thể lấy chênh lệch runtime của các lượt cùng thất bại làm bằng chứng chất lượng.

Follow-up ở đúng reference n: `local_feasible` tìm lại 4/4 target, mean wall 10,24s; `auto_feasible` cũng 4/4, mean 11,80s; `auto_open` 3/4 ở cùng seed/cap, mean 25,50s. Chọn profile `local_feasible` theo quy tắc đã ghi trước follow-up, để so tiếp hai controller đủ 120s. Không suy rằng local search luôn thắng chỉ từ bốn input này.

Có một output `spaces_feasible` ở set_000563 được native xuất thành công nhưng checker độc lập loại: khe khoảng **0,9999976357mm**, thấp hơn 1mm hơn epsilon 1e-6mm. Đây là lỗi hình học khi đối chiếu chuẩn checker, không phải process crash. Đã giữ output/certificate/metrics, không sửa checker hoặc làm tròn khe để nhận nghiệm. Profile này không đạt điều kiện 4/4 accepted để được chọn.

## Case study từ đối chứng mới, không dùng để chỉnh controller

set_000508: reference thử 13/12/13/13 bộ, mỗi lượt tối đa 24s; chỉ tìm được 12 bộ. Controller đã khóa thử 13 bộ (24s, chưa được), tìm lại 12 bộ trong khoảng 0,93s, rồi tìm được 13 bộ trong khoảng 39,3s của một lượt có cap 48s. Phần còn lại thử 14 bộ nhưng giữ incumbent 13. Cả hai output được checker cũ nhận.

Ca này cho thấy một cơ chế phù hợp với giả thuyết: feasibility có thể giải phóng thời gian ở mức N dễ, để dành cho một lượt liên tục dài hơn ở N+1. Vì engine và lịch thời gian cùng thay đổi, không quy toàn bộ lợi ích riêng cho một yếu tố. Đây là quan sát một input, không phải kết luận ổn định toàn tập; không thay source/controller sau khi quan sát ca này.
