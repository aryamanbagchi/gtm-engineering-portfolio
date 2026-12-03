"""Build the fixture desk twice into separate folders and show they are byte-identical.

python3 tests/fixture_demo.py [out_dir]   (default: workspace/_fixture_demo, git-ignored)
Refuses to reuse an existing folder (the project never deletes files).
"""
import filecmp
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fixture_build  # noqa: E402

out = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parent / "workspace" / "_fixture_demo"
if out.exists():
    sys.exit("%s already exists; pass a new folder (nothing is deleted)." % out)
paths = []
for name in ("a", "b"):
    fixture_build.build(out / name)
    paths.append(out / name / "lemlist" / "runs" / fixture_build.RUN1 / "DESK.md")
same = filecmp.cmp(paths[0], paths[1], shallow=False)
print("DESK.md:", paths[0])
print("identical across two independent builds:", same)
sys.exit(0 if same else 1)
