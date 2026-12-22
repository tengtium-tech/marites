"""Runs the conformance suite against a variant and records the run (DOC-VERIFY §9).

    pip install -r conformance/backend/requirements.txt
    MARITES_BACKEND_IMAGE=<image> MARITES_FRONTEND_IMAGE=<image> python conformance/run.py <variant repository> <output folder>

Writes <run id>.json and, beside it, the folder <run id>/ with each case's evidence. Exits 1 when a case did not pass.
Needs Docker, Python and Node.js. --keep leaves the compose setup running.
"""
import argparse
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPEC = HERE.parent
COMPOSE = ["docker", "compose", "-f", str(HERE / "compose.yaml"), "--profile", "core"]
READY_WITHIN_SECONDS = 120


def now():
    return datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def output(*command, cwd=None):
    return subprocess.run(command, cwd=cwd, check=True, capture_output=True, text=True, encoding="utf-8").stdout.strip()


def commit(repository):
    changed = output("git", "status", "--porcelain", cwd=repository)
    return output("git", "rev-parse", "HEAD", cwd=repository) + ("-changed" if changed else "")


def wait_until_ready():
    deadline = time.monotonic() + READY_WITHIN_SECONDS
    ports = [8080, 8081, 8082, 8083, 8084, 8085]  # every backend, through the gateway (DR-029, DR-032, DR-038)
    while ports:
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{ports[0]}/api/v1/auth/options", timeout=5).close()
            ports.pop(0)
            continue
        except (urllib.error.URLError, OSError) as error:
            if time.monotonic() > deadline:
                raise SystemExit(f"run: the compose setup did not answer within {READY_WITHIN_SECONDS} s: {error}")
            time.sleep(1)


def backend_suite(environment, results):
    subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", str(HERE / "backend")],
                   env={**environment, "MARITES_RESULTS": str(results)})
    return {case: (entry["result"], "\n".join(entry["evidence"])) for case, entry in json.loads(results.read_text("utf-8")).items()}


def frontend_suite(environment, results):
    npm, npx = shutil.which("npm"), shutil.which("npx")
    subprocess.run([npm, "ci", "--no-fund", "--no-audit"], cwd=HERE / "frontend", check=True)
    # The browser of the pinned Playwright, which `npm ci` does not fetch. A no-op when it is already there.
    subprocess.run([npx, "playwright", "install", "chromium"], cwd=HERE / "frontend", check=True)
    subprocess.run([npx, "playwright", "test"], cwd=HERE / "frontend",
                   env={**environment, "MARITES_RESULTS": str(results), "PYTHON": sys.executable})

    cases = {}

    def visit(suite):
        for spec in suite.get("specs", []):
            runs = [result for t in spec["tests"] for result in t["results"]]
            errors = [error.get("message", "") for result in runs for error in result.get("errors", [])]
            passed = spec["ok"] and bool(runs) and all(result["status"] == "passed" for result in runs)
            add(cases, spec["title"].split()[0], "pass" if passed else "fail", "\n".join([spec["title"], *errors]))
        for child in suite.get("suites", []):
            visit(child)

    report = json.loads(results.read_text("utf-8"))
    visit(report)
    if report["errors"]:
        raise SystemExit(f"run: the frontend suite did not start: {report['errors']}")
    return cases


def add(cases, case, result, evidence):
    """A case can have several tests, and tests in both suites: it passes when all of them pass."""
    before, earlier = cases.get(case, ("pass", ""))
    worst = next(r for r in ("fail", "not_run", "pass") if r in (before, result))
    cases[case] = (worst, f"{earlier}\n{evidence}".strip())


def entries(case, cases, run_id):
    """The case's result entries: one per RabbitMQ version for a provider case (DOC-VERIFY §9), not_run when it has no code."""
    mine = sorted(key for key in cases if key.split()[0] == case)
    if not mine:
        return [{"case": case, "result": "not_run"}]
    out = []
    for key in mine:
        entry = {"case": case}
        if len(key.split()) == 3:
            entry |= {"provider": key.split()[1], "rabbitmqVersion": key.split()[2]}
        out.append(entry | {"result": cases[key][0], "evidence": f"{run_id}/{key.replace(' ', '-')}.txt"})
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("variant", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--keep", action="store_true")
    arguments = parser.parse_args()

    variant_file = (arguments.variant / "conformance.json").resolve()
    variant = json.loads(variant_file.read_text("utf-8"))
    started, variant_commit = now(), commit(variant_file.parent)
    run_id = f"{re.sub('[-:]', '', started)}-{variant_commit[:7]}"
    folder = arguments.out.resolve() / run_id
    folder.mkdir(parents=True)
    clock = folder / "clock"
    clock.mkdir()
    (clock / "offset").write_text("0", encoding="utf-8")  # DR-029: one clock for every backend, only ever raised
    environment = {**os.environ, "MARITES_VARIANT_FILE": str(variant_file), "MARITES_CLOCK_DIR": str(clock)}
    os.environ["MARITES_CLOCK_DIR"] = str(clock)  # read by docker compose
    services = json.loads(output(*COMPOSE, "config", "--format", "json"))["services"]

    cases = {}
    try:
        subprocess.run([*COMPOSE, "up", "-d", "--quiet-pull"], check=True)
        wait_until_ready()
        for suite in (backend_suite, frontend_suite):
            for case, (result, evidence) in suite(environment, folder / f"{suite.__name__}.json").items():
                add(cases, case, result, evidence)
    finally:
        with open(folder / "compose.log", "w", encoding="utf-8") as log:
            subprocess.run([*COMPOSE, "logs", "--no-color"], stdout=log, stderr=log)
        if not arguments.keep:
            subprocess.run([*COMPOSE, "down", "-v", "--remove-orphans"], check=True)

    for case, (_, evidence) in cases.items():
        (folder / f"{case.replace(' ', '-')}.txt").write_text(evidence, encoding="utf-8")

    # A case without code yet is recorded as not run, never left out (DOC-VERIFY §9).
    known = re.findall(r"^\| (TC-[A-Z0-9]+-\d+) \|", (SPEC / "10-verification.md").read_text("utf-8"), re.M)
    if unknown := {case.split()[0] for case in cases} - set(known):
        raise SystemExit(f"run: not in DOC-VERIFY: {sorted(unknown)}")
    record = {
        "variant": variant["variant"],
        "variantCommit": variant_commit,
        "specVersion": re.search(r"^  version: (\S+)", (SPEC / "contract/openapi.yaml").read_text("utf-8"), re.M)[1],
        "suiteCommit": commit(SPEC),
        "startedAt": started,
        "finishedAt": now(),
        "environment": {"profiles": ["core"], "images": {name: service["image"] for name, service in sorted(services.items())}},
        "results": [entry for case in known for entry in entries(case, cases, run_id)],
    }
    path = folder.with_suffix(".json")
    path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8", newline="\n")

    for case, (result, _) in sorted(cases.items()):
        print(f"{result:8}{case}")
    print(f"recorded in {path}")
    return 0 if all(result == "pass" for result, _ in cases.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
