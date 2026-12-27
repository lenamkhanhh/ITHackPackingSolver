# Nguồn và giấy phép

## Thư viện Python

Bản được khóa trong [requirements.lock.txt](requirements.lock.txt).

| Thư viện | Bản | Giấy phép | Dùng để |
|---|---|---|---|
| [spyrrow](https://github.com/PaulDL-RS/spyrrow) | 0.10.0 | MIT | Giác sơ đồ từ Python |
| [NumPy](https://numpy.org/) | 2.3.5 | BSD-3-Clause | Tính toán số |
| [SciPy](https://scipy.org/) | 1.16.3 | BSD-3-Clause | Quy hoạch tuyến tính và nguyên, qua [HiGHS](https://highs.dev/) (MIT) |
| [Shapely](https://shapely.readthedocs.io/) | 2.1.2 | BSD-3-Clause | Hình học |
| [psutil](https://github.com/giampaolo/psutil) | 7.2.2 | BSD-3-Clause | Đo bộ nhớ trống khi chạy bộ đo |

Chỉ dùng khi kiểm thử: pytest, pluggy, iniconfig (MIT), coverage (Apache-2.0), Pygments (BSD-2-Clause), colorama (BSD-3-Clause), packaging (Apache-2.0 hoặc BSD-2-Clause).

## Động cơ giác biên dịch sẵn (`engine/`)

| Thành phần | Bản | Giấy phép |
|---|---|---|
| [spyrrow](https://github.com/PaulDL-RS/spyrrow) | 0.10.0 | [MIT](engine/LICENSE-spyrrow.txt) |
| [sparrow](https://github.com/JeroenGar/sparrow) | commit `b8ef033` | [MIT](engine/LICENSE-sparrow.txt) |
| [jagua-rs](https://github.com/JeroenGar/jagua-rs) | 2.0.0, không sửa | MPL-2.0 |

Thuật toán giác nền là của các tác giả trên. Đội biên dịch lại với AVX2 và thêm [một bản vá](engine/constructors.patch) để tạo lời giải từ Python. [Cách biên dịch và số đo](engine/README.md).

## Web

| Thành phần | Giấy phép |
|---|---|
| [three.js](https://threejs.org), gồm OrbitControls và RoomEnvironment | [MIT](finals_web/vendor/three-LICENSE.txt) |
| Phông Bricolage Grotesque | [OFL](finals_web/fonts/BricolageGrotesque-OFL.txt) |
| Phông Shrikhand VN | [OFL](finals_web/fonts/ShrikhandVN-OFL.txt) |

## Dữ liệu

[dataset-FinalHackathon](https://github.com/miqua2308/dataset-FinalHackathon/tree/988dae4f34e2b957d261f9e8d6a05b55343dd400) của ban tổ chức, bản `988dae4`, [mô tả các đơn](finals_data/README.md). Giữ trong phạm vi dự án; cần xác nhận quyền phân phối trước khi công khai.

## Mã có sẵn của đội

- Giao diện và cảnh vải 3D lấy từ sản phẩm vòng loại [xep-rap-song-song](https://github.com/VinhTg/xep-rap-song-song).
- [Bộ dịch chuyển SLP](experiments/bolt_z300/slp_compact.py) lấy từ mã vòng loại. Nguồn của vòng loại ghi trong [bản lưu THIRD_PARTY](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/0b1619c513c4eea7411e2758d5acc3956b2c23f5/THIRD_PARTY.md).
- Phạm vi đầy đủ: [phần khai báo trong README](README.md#khai-báo-theo-điều-9-và-10-của-thể-lệ).

[Thư mục nghiên cứu](docs/RESEARCH.md) liệt kê tài liệu đã tham khảo.
