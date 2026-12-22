"""Prepare the frozen industrial prompt experiment or refresh its comparison."""
import os

from llm.gateway.prompts import identity
from . import remote, transfer, relaxed

FOLDER = relaxed.FOLDER.with_name("datasance-industrial-grounded")


def prepare(folder=FOLDER):
    remote.check_prompt(identity("industrial"), remote.GROUNDED)
    tasks = remote.workload(remote.GROUNDED, relaxed.FOLDER)
    remote.schedule(remote.GROUNDED, tasks=tasks)
    folder.mkdir(exist_ok=True)
    frozen = folder / "industrial-v2.json"
    if not frozen.exists():
        frozen.write_bytes((relaxed.FOLDER / frozen.name).read_bytes())
    if remote.workload(remote.GROUNDED, folder) != tasks:
        raise ValueError("Frozen inputs changed")
    for kind in ("client", "sampler"):
        path = folder / (kind + ".paste")
        payload = transfer.bundle(kind, frozen)+"\n"
        if not path.exists():
            path.write_text(payload)
        elif path.read_text() != payload:
            raise ValueError(f"Existing bundle differs: {path}. Check before replacing.")
    print(folder, remote.digest(tasks), identity("industrial"))
    return tasks


if __name__ == "__main__":
    os.umask(0o077)
    tasks = prepare()
    generic = relaxed.outcomes(relaxed.FOLDER, tasks)
    grounded = relaxed.outcomes(FOLDER, tasks, remote.GROUNDED)
    cells = [[a[-2], b[0], a[-1], b[1]] for a, b in zip(generic, grounded)]
    relaxed.chart(tasks, cells, grounded=True)
