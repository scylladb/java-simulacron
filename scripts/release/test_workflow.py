"""Pin the release workflows: publish only a merged release PR, and push only its tag."""

import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import textwrap
import unittest

import release_pr
import release_project as project

ROOT = Path(__file__).resolve().parents[2]


def read(name):
    return (ROOT / f".github/workflows/{name}.yml").read_text()


def step(workflow, name):
    return next(text for text in re.split(r"(?m)^      - name: ", workflow)
                if text.startswith(name + "\n"))


def script(workflow, name):
    return textwrap.dedent(step(workflow, name).split("        run: |\n", 1)[1])


class WorkflowTests(unittest.TestCase):
    def test_merged_pr_is_verified_before_credentials_are_used(self):
        workflow = read("release")
        handoff, release = workflow.split("\n  release:\n", 1)
        self.assertIn(f"  push:\n    branches: [{project.BRANCH}]\n    paths: [pom.xml]\n", workflow)
        self.assertNotIn("pull_request_target", workflow)
        self.assertIn("release_pr.py handoff", handoff)
        for text in ("environment:", "secrets.", ": write"):
            self.assertNotIn(text, handoff)
        self.assertIn("    needs: handoff\n    if: needs.handoff.outputs.release == 'true'\n", release)
        self.assertIn("    environment: release\n", release)
        self.assertLess(release.index("release_pr.py publish-input"), release.index("secrets."))
        self.assertLess(release.index("name: Prepare release"),
                        release.index("name: Tag the merged release commit"))
        self.assertLess(release.index("name: Tag the merged release commit"),
                        release.index("name: Perform release"))
        self.assertLess(release.index("name: Perform release"), release.index("name: Push release tag"))

    def test_only_the_release_tag_is_pushed(self):
        for name in ("release", "release-dry-run", "release-pr"):
            workflow = read(name)
            pushes = re.findall(r"git push.*", workflow)
            self.assertEqual(pushes, ['git push origin "refs/tags/$VERSION"'] if name == "release" else [])
            self.assertEqual(workflow.count("uses: actions/checkout@"),
                             workflow.count("persist-credentials: false"))
            for action in re.findall(r"uses: (\S+)", workflow):
                self.assertRegex(action, r"@[0-9a-f]{40}$")

    def test_dry_run_cannot_push_or_publish(self):
        workflow = read("release-dry-run")
        self.assertIn("permissions:\n  contents: read\n", workflow)
        self.assertNotIn(": write", workflow)
        self.assertNotRegex(workflow, r"(?m)(?:make|\") release$")
        self.assertRegex(workflow, r"(?m)(?:make|\") release-dry-run$")

    def test_release_pr_uses_the_release_jdk_without_credentials(self):
        workflow = read("release-pr")
        for text in ("secrets.", ": write", "environment:"):
            self.assertNotIn(text, workflow)
        self.assertIn("ref: ${{ github.event.pull_request.base.sha }}", workflow)
        self.assertIn("ref: ${{ needs.candidate.outputs.target }}", workflow)
        self.assertIn("    name: " + release_pr.GATE + "\n", workflow)
        self.assertEqual(release_pr.WORKFLOW, ".github/workflows/release-pr.yml")
        versions = {name: re.findall(r"java-version: (.*)", read(name))
                    for name in ("release", "release-dry-run", "release-pr")}
        self.assertEqual(len(versions["release"]), 1)
        self.assertEqual(versions["release"], versions["release-pr"])
        self.assertEqual(versions["release"], versions["release-dry-run"])

    def test_tag_holds_the_merged_commit_only_when_the_source_matches(self):
        workflow = read("release")
        version = "9.8.7.6"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = root / "repo"
            repo.mkdir()
            env = {**os.environ, "RUNNER_TEMP": str(root), "GIT_CONFIG_NOSYSTEM": "1",
                   "GIT_CONFIG_GLOBAL": os.devnull, "PYTHONDONTWRITEBYTECODE": "1"}
            for role in ("AUTHOR", "COMMITTER"):
                env.update({f"GIT_{role}_NAME": "t", f"GIT_{role}_EMAIL": "t@example.com"})
            (root / "release-safety").symlink_to(ROOT / "scripts/release", target_is_directory=True)

            def git(*args):
                return subprocess.run(["git", *args], cwd=repo, env=env, check=True,
                                      capture_output=True, text=True).stdout.strip()

            def commit(content, *parents):
                (repo / "version").write_text(content)
                git("add", "version")
                return git("commit-tree", git("write-tree"), *parents, "-m", content)

            git("init", "--quiet")
            base = commit("development")
            prepared = commit("release", "-p", base)
            landed = git("commit-tree", prepared + "^{tree}", "-p", base, "-m", "squash")
            other = commit("something else", "-p", base)
            outputs = root / "outputs"
            (root / "landed").mkdir()
            (root / "landed/release.json").write_text(json.dumps({"landed": landed}))
            export = next(line for line in script(workflow, "Reverify the merged PR and its validation")
                          .splitlines() if line.startswith("jq "))
            subprocess.run(["bash", "-e", "-c", export], env={**env, "GITHUB_OUTPUT": str(outputs)},
                           check=True)
            self.assertEqual(outputs.read_text(), f"commit={landed}\n")
            for source, accepted in ((prepared, True), (other, False)):
                with self.subTest(accepted=accepted):
                    git("tag", "-a", "-f", "-m", "prepared", version, source)
                    result = subprocess.run(
                        ["bash", "-e", "-c", script(workflow, "Tag the merged release commit")],
                        cwd=repo, capture_output=True, text=True,
                        env={**env, "VERSION": version, "BASE": base, "LANDED": landed,
                             "TREE": git("rev-parse", landed + "^{tree}")})
                    self.assertEqual(result.returncode == 0, accepted, result.stderr)
                    self.assertEqual(git("rev-parse", version + "^{commit}"),
                                     landed if accepted else source)
            self.assertEqual(git("cat-file", "-t", version), "tag")


if __name__ == "__main__":
    unittest.main()
