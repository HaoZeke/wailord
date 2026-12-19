"""Generate the experiment tree from rendered JSON context.

Values are loaded as data. They are not interpolated into this file.
"""
import json
import os
import shlex
import shutil
from pathlib import Path

import wailord.io as waio
from wailord._utils import safe_segment

CUR = Path().resolve()
ctx = json.loads((CUR / "wailord_context.json").read_text(encoding="utf-8"))


def _copy_file(src: Path, dest: Path) -> None:
    if dest.is_symlink():
        raise ValueError(f"refusing to write through symlink {dest}")
    data = Path(src).read_bytes()
    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW
    fd = os.open(dest, flags, 0o644)
    with os.fdopen(fd, "wb") as handle:
        handle.write(data)


orca_yml = Path(ctx["orca_yml"])
inp_xyz = Path(ctx["inp_xyz"])
_copy_file(orca_yml, CUR / "orca.yml")
if inp_xyz.is_dir():
    stem = safe_segment(inp_xyz.stem, "xyz directory")
    dest = CUR / stem
    if dest.exists() or dest.is_symlink():
        raise ValueError(f"refusing to copy xyz tree onto {dest}")
    shutil.copytree(inp_xyz, dest, symlinks=False)
else:
    _copy_file(inp_xyz, CUR / "inp.xyz")

job = CUR / "basejob.sh"
if job.is_file():
    original = job.read_text(encoding="utf-8")
    if "__WAILORD_ORCA_ROOT__" in original:
        if job.is_symlink():
            raise ValueError("refusing to write through symlink basejob.sh")
        quoted = shlex.quote(str(ctx.get("orca_root", "")))
        updated = original.replace("__WAILORD_ORCA_ROOT__", quoted)
        flags = os.O_WRONLY | os.O_TRUNC | os.O_NOFOLLOW
        fd = os.open(job, flags)
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(updated)

ymlt = waio.inp.inpGenerator(CUR / "orca.yml")
ymlt.prjname = safe_segment(str(ctx["project_name"]), "project_name")
ymlt.parse_yml()
