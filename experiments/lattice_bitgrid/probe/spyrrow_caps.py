"""Print what the local spyrrow build supports (set_tuning, solve(overrides=...)). Read-only probe."""
import inspect
import sys

sys.path.insert(0, sys.argv[1] if len(sys.argv) > 1 else r"D:\.Code\ITHackPackingSolver\bench\work\runtime\patched")
import spyrrow  # noqa: E402

print("file", spyrrow.__file__)
print("set_tuning", hasattr(spyrrow, "set_tuning"))
print("attrs", sorted(a for a in dir(spyrrow) if not a.startswith("_")))
try:
    print("solve doc", (spyrrow.StripPackingInstance.solve.__doc__ or "")[:600])
except Exception as e:  # noqa: BLE001
    print("solve doc error", e)
try:
    print("signature", inspect.signature(spyrrow.StripPackingInstance.solve))
except Exception as e:  # noqa: BLE001
    print("signature error", e)
