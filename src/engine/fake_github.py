"""GitHub giả trong bộ nhớ, đúng protocol GitHubClient (src/workers/context.py). Dùng cho test và chạy thử không cần token."""

from __future__ import annotations


class FakeGitHub:
    def __init__(self, repo: str = "demo-org/demo", start: int = 12):
        self.repo, self._next = repo, start
        self.issues: dict[int, dict] = {}
        self.prs: dict[int, dict] = {}
        self.comments: list[tuple[int, str]] = []
        self.calls: list[tuple] = []
        self.labels_made: set[str] = set()
        self.branches: set[str] = {"main", "develop"}

    def _num(self) -> int:
        n, self._next = self._next, self._next + 1
        return n

    def _url(self, kind: str, n: int) -> str:
        return f"https://github.com/{self.repo}/{kind}/{n}"

    def create_issue(self, title, body, labels):
        n = self._num()
        self.issues[n] = {"title": title, "body": body, "labels": list(labels), "assignees": [], "state": "open"}
        self.calls.append(("create_issue", n, title))
        return n, self._url("issues", n)

    def set_labels(self, number, labels):
        self.issues.setdefault(number, {"labels": [], "assignees": [], "state": "open"})["labels"] = list(labels)
        self.calls.append(("set_labels", number, tuple(labels)))

    def add_labels(self, number, labels):
        cur = self.issues.setdefault(number, {"labels": [], "assignees": [], "state": "open"})["labels"]
        cur += [l for l in labels if l not in cur]
        self.calls.append(("add_labels", number, tuple(labels)))

    def assign(self, number, logins):
        target = self.prs.get(number) or self.issues.setdefault(number, {"labels": [], "assignees": [], "state": "open"})
        target.setdefault("assignees", []).extend(logins)
        self.calls.append(("assign", number, tuple(logins)))

    def find_open_pr(self, head_branch):
        for n, p in self.prs.items():
            if p["head"] == head_branch and p["state"] == "open":
                return n, self._url("pull", n)
        return None

    def open_pr(self, head_branch, title, body, base="develop"):
        n = self._num()
        self.prs[n] = {"head": head_branch, "base": base, "title": title, "body": body, "state": "open", "reviewers": []}
        self.calls.append(("open_pr", n, head_branch))
        return n, self._url("pull", n)

    def request_review(self, pr_number, logins):
        self.prs[pr_number]["reviewers"] += logins
        self.calls.append(("request_review", pr_number, tuple(logins)))

    def ci_status(self, pr_number):
        """CI giả: mặc định xanh; test đặt self.ci[pr] = [("failure", ["lint: ..."]), ...] để thử CI đỏ hoặc đang chạy."""
        seq = getattr(self, "ci", {}).get(pr_number)
        if seq:
            return seq.pop(0) if len(seq) > 1 else seq[0]
        return "success", []

    def merge_pr(self, pr_number):
        self.prs[pr_number]["state"] = "merged"
        self.calls.append(("merge_pr", pr_number))
        return "f" * 40

    def branch_behind(self, branch, base):
        """Test đặt self.behind[branch] = [3, 0, ...] để giả branch tụt develop (lấy lần lượt, phần tử cuối giữ nguyên)."""
        seq = getattr(self, "behind", {}).get(branch)
        n = (seq.pop(0) if len(seq) > 1 else seq[0]) if seq else 0
        self.calls.append(("branch_behind", branch, base, n))
        return n

    def merge_base_into(self, branch, base):
        """Test đặt self.conflicts = {branch} để giả xung đột khi merge develop vào branch."""
        if branch in getattr(self, "conflicts", set()):
            self.calls.append(("merge_base_into", branch, base, "conflict"))
            return "conflict"
        self.behind = getattr(self, "behind", {})
        self.behind[branch] = [0]
        self.calls.append(("merge_base_into", branch, base, "updated"))
        return "updated"

    def close_issue(self, number, comment):
        self.comment(number, comment)
        self.issues.setdefault(number, {"labels": [], "assignees": []})["state"] = "closed"
        self.calls.append(("close_issue", number))

    def read_issue(self, number):
        return self.issues[number]

    def comment(self, number, body):
        self.comments.append((number, body))
        self.calls.append(("comment", number))
        return f"{self._url('issues', number)}#issuecomment-{len(self.comments)}"

    def read_pr(self, number):
        return self.prs[number]

    # ---- chuẩn bị repo
    def ensure_labels(self, labels):
        made = [n for n in labels if n not in self.labels_made]
        self.labels_made.update(made)
        self.calls.append(("ensure_labels", made))
        return made

    def create_branch(self, branch, base):
        new = branch not in self.branches
        self.branches.add(branch)
        self.calls.append(("create_branch", branch, base))
        return new

    def put_file(self, branch, path, content, message):
        self.files = getattr(self, "files", {})
        self.files[(branch, path)] = content
        self.calls.append(("put_file", branch, path))
        return f"https://github.com/{self.repo}/blob/{branch}/{path}"

    def delete_branch(self, branch):
        self.branches.discard(branch)
        self.calls.append(("delete_branch", branch))
