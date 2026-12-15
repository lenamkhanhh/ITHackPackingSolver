# Nguồn và attribution

- [PackingSolver](https://github.com/fontanf/packingsolver), Florian Fontan và contributors: native binary chính thức, nguồn pinned tại commit `b8653b9db56aaf2193118f9ca7dedf0b52f0399c`. Giữ [LICENSE MIT](solver/PS_WARM/LICENSE-packingsolver); binary giữ nguyên byte. Hash và source đối chiếu ở [runtime proof](results/cleanup/runtime_source_proof.json); manifest/build lịch sử phục hồi theo [cleanup log](docs/CLEANUP_LOG.md).
- [ITHackathon](https://github.com/miqua2308/ITHackathon): nguồn public train data và demo đã thu thập trong research ban đầu; giữ các README/notice của nguồn.
- [spyrrow](https://github.com/PaulDL-RS/spyrrow), [Sparrow](https://github.com/JeroenGar/sparrow), [jagua-rs](https://github.com/JeroenGar/jagua-rs): backend/phụ thuộc của các thí nghiệm ban đầu; bản được khuyến nghị dùng PackingSolver native. Dependency được cài bằng package manager theo lock.
- NumPy, Shapely/GEOS, psutil, pytest, coverage: giấy phép đi kèm các package và dependency của chúng. LICENSE MIT của PackingSolver không được suy thành giấy phép của mọi dependency hoặc mọi tài liệu thu thập.

Các PDF/trang nguồn và dữ liệu được giữ để nghiên cứu, đối chiếu provenance trong repo private. Không tuyên bố sở hữu tài liệu của bên thứ ba.

Đợt PS_WARM có hai Linux binary dựng từ cùng commit upstream: rebuilt_irregular
và warm_runner trong solver/PS_WARM/bin/. Runner project gọi API local_search upstream;
cold/warm cùng thư viện. Compiler/flags và SHA nằm trong BUILD_PROVENANCE/PLAN.
Binary Windows/checker cũ giữ nguyên. Giấy phép engine và từng dependency vẫn
thuộc nguồn tương ứng, không coi toàn bộ bundle là một sản phẩm MIT duy nhất.

Research PS_NEXT lưu docs/requirements/LICENSE của
[alehuger/rl_nester](https://github.com/alehuger/rl_nester) tại commit
`fe29036dfbb6b0d693fa4fb97358baad25e48a8a`; license MIT gốc được giữ trong
docs/research/licenses/rl_nester_LICENSE. Đây là tài liệu đánh giá khả năng tích hợp, không
phải một backend đã chạy của project; weights/CGAL wheel chưa xác minh.
