"""Stage only the two compiled clients and the cloud adapter in the Sites checkout."""

import json
import runpy
import shutil
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
root = here.parent
target = Path(sys.argv[1]).resolve()
assert (target / ".openai/hosting.json").is_file()
assert target != root and root not in target.parents
content = runpy.run_path(str(root / "server/content.py"))
course = {k: content[k] for k in ("BANK", "NODES", "GRAPH", "GOALS")}
course["VERSION"] = (root / "VERSION").read_text().strip()
for folder in ("worker", "drizzle", "tests"):
    for file in (here / folder).glob("*"):
        if file.suffix in {".js", ".mjs", ".sql"}:
            shutil.copyfile(file, target / folder / file.name)
for f in ("package.json", "package-lock.json", "build.mjs", ".gitignore"):
    shutil.copyfile(here / f, target / f)
(target / "worker/course.json").write_text(
    json.dumps(course, ensure_ascii=False, indent=2), "utf8"
)
for client, build in [("web", "web/dist"), ("m", "mobile/dist/build/h5")]:
    src = root / build
    dest = target / "public-src" / client
    assert (src / "index.html").is_file()
    for path in src.rglob("*"):
        if path.is_file() and path.suffix in {".js", ".css", ".svg", ".html"}:
            out = dest / path.relative_to(src)
            out.parent.mkdir(parents=True, exist_ok=True)
            data = path.read_text("utf8")
            for password in ("Teach@123", "Learn@123", "Admin@123"):
                data = data.replace(password, "")
            out.write_text(data, encoding="utf8", newline="\n")
