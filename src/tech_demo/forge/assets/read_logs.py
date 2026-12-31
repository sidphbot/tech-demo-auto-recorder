import ast
import json
from pathlib import Path

d = {}
logs = json.loads(Path("traces.json").read_text())
if __name__ == "__main__":
    for rev in ["master", "autopilot"]:
        for state in ["before", "after"]:
            lines = logs[rev + "-" + state]
            a = {}
            for s in lines:
                if s.startswith(("bound ", "export_replay ")):
                    key, initial, final, events = s.split(maxsplit=3)
                    step, dec, err = ast.literal_eval(events.split("=", 1)[1])[0]
                    a[key] = {
                        "initial": initial.split("=")[1],
                        "final": final.split("=")[1],
                        "step": step,
                        "decision": dec,
                        "error": err,
                    }
                elif s.startswith("Exported recipe: "):
                    a["recipe"] = json.loads(s.split(": ", 1)[1])[0]
            if state in d:
                assert d[state] == a
            d[state] = a
    assert "params" not in d["before"]["recipe"] and d["after"]["recipe"]["params"]["lr"] == float(
        d["before"]["bound"]["final"]
    )
    assert d["after"]["bound"] == d["after"]["export_replay"]
    assert d["before"]["export_replay"]["error"] == "no_params"
    assert d["after"]["bound"]["final"] == "0.003" and d["after"]["bound"]["step"] == 10
    assert (
        d["before"]["bound"] == d["after"]["bound"]
        and d["before"]["export_replay"]["final"] == "0.01"
    )
    d["revisions"] = {
        "master": "3d6d12b8650f636343c917c05f64e3ddf31a4cde",
        "autopilot-spec-v1": "1aed7de5a8099c5b6ca38ec9f44b098d4b284e51",
    }
    Path("proof/hotcb.json").write_text(json.dumps(d, indent=2))
