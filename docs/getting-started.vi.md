# Bắt đầu

Hướng dẫn này đưa một tính năng từ ý tưởng tới merge bằng Claude Code và gin-workflow.

Mỗi thay đổi đi qua các cổng chất lượng được ghi nhận:

```mermaid
flowchart LR
  D["discuss"] -->|"requirement_confirmed"| P["plan"]
  P -->|"plan_approved, orchestration_ready"| E["execute"]
  E --> S["ship"]
```

---

## Điều kiện tiên quyết { #prerequisites }

1. Python 3.11 trở lên và Git.
2. Claude Code và plugin `gin`, từ marketplace:
   ```text
   /plugin marketplace add giangdhwhtbr/gin-workflow
   /plugin install gin@gin-workflow-marketplace
   /plugin install gin-qa@gin-workflow-marketplace
   ```
   Dòng cuối là [add-on QA](guides/qa.md), tùy chọn. Với Codex, Antigravity, OpenCode hoặc Copilot, chạy `install.sh`; trên Windows PowerShell, xem [hướng dẫn Windows](guides/windows.md) để dùng `install.ps1`.
3. Tùy chọn: [Beads](https://github.com/gastownhall/beads) (`bd`) 1.3.4 trở lên để theo dõi task (`brew install beads` hoặc `npm install -g @beads/bd`, rồi `bd init` trong repository của bạn). Nếu không có, task là các file Markdown cục bộ.
4. Tùy chọn: [các công cụ khuyến nghị](guides/recommended-tools.md) như CodeGraph, giúp agent tra cứu code nhanh hơn.

---

## Thiết lập một lần { #one-time-setup }

Chạy setup trong Claude Code để cấu hình dự án:

```text
/gin:setup
```

Trong repository của nhóm, chỉ Tech Lead chạy `/gin:setup`, một lần, rồi commit `.agent-workflow/config.yaml`. Đồng đội làm theo [tham gia nhóm](guides/team.md#join-it-member) thay vì chạy setup.

Setup hỏi từng câu một và tạo `.agent-workflow/config.yaml`:
- Loại dự án: stage và shape, được phát hiện từ repository của bạn.
- Rigor: setup gợi ý `standard` cho codebase có sẵn (Git worktree cho công việc song song và review độc lập) và `easy` cho dự án mới; `strict` luôn dùng worktree và review ledger.
- Verify commands: các lệnh lint, typecheck, test, build và e2e của bạn (dự án mới sẽ được hỏi về stack thay vào đó).
- Code index: với codebase có sẵn, setup đề nghị chạy `codegraph init` khi đã cài CodeGraph.
- Theo dõi task: `markdown` (mặc định; file cục bộ dưới `.planning/tasks/`) hoặc `beads` (cần `bd`).

Mọi thứ chạy trong harness bạn đã mở.

Hãy commit `.agent-workflow/config.yaml` vào git.

---

## Quy trình làm tính năng { #feature-workflow }

### Discuss { #discuss }
```text
/gin:discuss Add an export-to-csv button on the user list
```
Claude đọc code hiện có, hỏi từng câu làm rõ, đề xuất các hướng tiếp cận và viết một specification vào `.planning/specs/<date>-<topic>-design.md` (hoặc `docs/changes/` ở chế độ SDD). Xác nhận thiết kế để qua cổng `requirement_confirmed`.

### Plan { #plan }
```text
/gin:plan export-csv-button
```
Claude chia spec đã xác nhận thành các track trong `.planning/plans/`, mỗi track có file, interface và các bước test-first. Duyệt plan để qua cổng `plan_approved`. Sau đó stage plan chạy [`gin orchestrate`](reference/cli.md#gin-orchestrate): lệnh tạo epic và các task track, tạo các worktree của track khi `project.worktree` yêu cầu, rồi qua cổng `orchestration_ready`.

### Execute { #execute }
```text
/gin:execute
```
Claude nhận track sẵn sàng tiếp theo, viết test thất bại trước, triển khai cho tới khi test qua, rồi chạy một review độc lập trong review ledger. Sau khi được duyệt, track được đóng. Lặp lại `/gin:execute` cho tới khi mọi track xong.

Các kiểm tra chất lượng không cần một stage riêng: `pre-commit` chạy lint và typecheck, `pre-push` chạy test (thêm build ở `standard` và `strict`, và e2e ở `strict`), còn CI là lớp bảo đảm cuối (`gin hooks install`, xem [tham chiếu CLI](reference/cli.md#gin-hooks)).

### Ship { #ship }
```text
/gin:ship
```
Claude đưa ra bốn lựa chọn: merge cục bộ, push và mở pull request, giữ branch, hoặc bỏ. Sau khi bạn đồng ý, `gin ship merge` tích hợp công việc, xóa các worktree và đóng epic (`shipped`). `gin ship pr` mở pull request, và `gin ship close` dọn dẹp và đóng epic sau khi nó được merge. Với `verify.run_at: push`, `merge` và `pr` chạy `gin evidence run`; nếu không, git hook và CI chạy test. Các bước: [`gin ship`](reference/cli.md#gin-ship).

---

## Lối tắt { #shortcuts }

- `/gin:workflow`: phát hiện trạng thái hiện tại và chạy stage kế tiếp.
- `/gin:quick <change>`: xử lý một thay đổi nhỏ (mặc định tối đa 5 file trong một module) mà không cần spec hay task.
- `/gin:progress`: hiển thị các task đang làm, sẵn sàng và bị chặn.

---

## Starter và hướng dẫn { #starters-and-guides }

- Dự án mới: [starter greenfield](starters/greenfield.md).
- Codebase legacy: [starter brownfield](starters/brownfield.md).
- Nhóm: [vai trò trong nhóm](roles.md).
