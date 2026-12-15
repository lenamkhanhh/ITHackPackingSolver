# Nguồn và attribution

- [PackingSolver](https://github.com/fontanf/packingsolver), Florian Fontan và contributors: native binary chính thức, nguồn pinned tại commit `b8653b9db56aaf2193118f9ca7dedf0b52f0399c`. Giữ [LICENSE MIT](solver/PS_WARM/LICENSE-packingsolver); binary giữ nguyên byte. Hash và source đối chiếu ở [runtime proof](results/cleanup/runtime_source_proof.json); manifest/build lịch sử phục hồi theo [cleanup log](docs/CLEANUP_LOG.md).
- [ITHackathon](https://github.com/miqua2308/ITHackathon): nguồn public train data và demo đã thu thập trong research ban đầu; giữ các README/notice của nguồn.
- [spyrrow](https://github.com/PaulDL-RS/spyrrow), [Sparrow](https://github.com/JeroenGar/sparrow), [jagua-rs](https://github.com/JeroenGar/jagua-rs):
  - Binary Linux x86-64 mặc định mới `solver/parity_i1/bin/sparrow_i1` được build từ [Sparrow](https://github.com/JeroenGar/sparrow) (MIT, commit pinned `6186a79ecc33ba74a4b559b74eb68910c830e073`, sử dụng [jagua-rs](https://github.com/JeroenGar/jagua-rs) MPL-2.0 khóa qua `solver/parity_i1/bin/Cargo.lock`), áp dụng 3 patch tự viết của team (`combined.patch`, `tune_patch.py`, `parity_c4_patch.py` — lưu kèm trong `solver/parity_i1/bin/`).
  - Giấy phép gốc đi kèm: [LICENSE-sparrow (MIT)](solver/parity_i1/bin/LICENSE-sparrow) và [LICENSE-jagua-rs (MPL-2.0)](solver/parity_i1/bin/LICENSE-jagua-rs).
  - SHA256 (`solver/parity_i1/bin/SHA256SUMS`): `67025bde09db35f4be84a6823d105ee9b0cc61cf535ab230a814fa8fda8d840c  sparrow_i1`.
  - Bản mặc định cũ dùng PackingSolver native vẫn được giữ nguyên tại `solver/solve_legacy.py`. Dependency Python được cài bằng package manager theo lock.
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
