from pathlib import Path as P
import os, shutil, subprocess as sp, hashlib, json, platform
from common import root, sha, apps

src = next(root.glob("06*/*/02*/src"))
b = P("build")
assert sha(apps[0] / "trafficmanager.diff") == sha(apps[1] / "trafficmanager.diff")
assert (
    sha(src / "trafficmanager.cpp")
    == json.loads((apps[0] / "environment.json").read_text())["trafficmanager_original"]
)
shutil.copytree(src, b, ignore=shutil.ignore_patterns("booksim", "*.o", "*.d"))
with (apps[0] / "trafficmanager.diff").open() as patch:
    sp.run(["patch", "-p1"], stdin=patch, cwd=b, check=True)
shutil.copyfile(P(__file__).with_name("monitor.hpp"), b / "monitor.hpp")


def insert(path, edits):
    s = path.read_text()
    for pattern, text, n in edits:
        assert s.count(pattern) == n, pattern
        s = s.replace(pattern, pattern + "\n" + text)
    path.write_text(s)


insert(
    b / "routers/iq_router.cpp",
    [
        ('#include "iq_router.hpp"', '#include "monitor.hpp"', 1),
        ("cur_buf->AddFlit(vc, f);", "    Probe::enter(GetSimTime(),f->id);", 1),
        (
            "cur_buf->RemoveFlit(vc);",
            "      Probe::leave(GetSimTime(),f->id,GetID(),input,vc);",
            2,
        ),
    ],
)
insert(
    b / "trafficmanager.cpp",
    [
        ('#include "trafficmanager.hpp"', '#include "monitor.hpp"', 1),
        ("f->itime = _time;", "                Probe::sent(_time,f);", 1),
        (
            "void TrafficManager::_RetireFlit( Flit *f, int dest )\n{",
            "    Probe::receive(_time,dest,f);",
            1,
        ),
        (
            "_net[subnet]->WriteOutputs( );\n    }",
            "    Probe::sample(_time,_net.at(0));",
            1,
        ),
    ],
)
with open("compile.log", "w") as log:
    sp.run(
        ["make", "-j10", "-o", "config.y", "-o", "config.l", "all"],
        cwd=b,
        stdout=log,
        stderr=sp.STDOUT,
        check=True,
    )
meta = dict(
    compiler=sp.check_output(["g++", "--version"], text=True).splitlines()[0],
    system=platform.platform(),
    python=platform.python_version(),
    source=str(src.relative_to(root)),
    patch=sha(apps[0] / "trafficmanager.diff"),
    source_files={
        s: sha(b / s)
        for s in [
            "trafficmanager.cpp",
            "routers/iq_router.cpp",
            "monitor.hpp",
            "traffic.cpp",
        ]
    },
    binary_sha256=sha(b / "booksim"),
)
P("environment.json").write_text(json.dumps(meta, indent=2) + "\n")
print(meta)
