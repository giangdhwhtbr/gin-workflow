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
   Member của một repository team chạy một script bootstrap thay cho các bước trên: `gin-team.ps1` trong PowerShell trên Windows, hoặc `gin-team.sh` trong WSL Ubuntu. Script cài Python, Git, `bd`, CLI của host, Claude Code và plugin. Xem [Tham gia (member)](guides/team.md#join-it-member), rồi chạy `/gin:team-setup`. Lead của team chạy `gin team init`, lệnh này cũng ghi `.claude/settings.json`.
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

Gõ `/gin` kèm điều bạn muốn, và Claude đưa yêu cầu đi qua các stage:

```text
/gin Add an export-to-csv button on the user list
```

Claude chỉ dừng ở nơi một người cần quyết định. Bạn đưa ra ba quyết định: xác nhận specification, duyệt plan, và chọn cách ship.

1. Discuss: Claude đọc code hiện có, hỏi từng câu làm rõ và viết một specification vào `.planning/specs/<date>-<topic>-design.md` (hoặc `docs/changes/` ở chế độ SDD). Xác nhận của bạn qua cổng `requirement_confirmed`.
2. Plan: một subagent soạn các track trong `.planning/plans/` ở một context mới, và Claude cho bạn xem bản tóm tắt track. Duyệt của bạn qua cổng `plan_approved`, rồi [`gin orchestrate`](reference/cli.md#gin-orchestrate) tạo epic và các task track.
3. Execute: Claude chạy các track sẵn sàng, mỗi track viết test trước và được review độc lập.
4. Ship: Claude đưa ra bốn lựa chọn: merge cục bộ, push và mở pull request, giữ branch, hoặc bỏ. Xem [`gin ship`](reference/cli.md#gin-ship) để biết mỗi lựa chọn chạy gì.

Mặc định `/gin` đi tiếp vào execute ngay sau orchestration. Để dừng ở đó và xem lại trước, đặt `project.auto_execute: false` ([cấu hình](reference/config.md)).

Các kiểm tra chất lượng không cần một stage riêng: `pre-commit` chạy lint và typecheck, `pre-push` chạy test (thêm build ở `standard` và `strict`, và e2e ở `strict`), còn CI là lớp bảo đảm cuối (`gin hooks install`, xem [tham chiếu CLI](reference/cli.md#gin-hooks)).

Khi `/gin` dừng, dòng cuối của nó là `Next: /clear, then /gin`. Hãy clear session rồi gõ `/gin` để đi tiếp với context mới.

---

## Các tình huống sử dụng { #use-cases }

### Một tính năng mới { #a-new-feature }

Gõ `/gin <request>`, như ở mục trước. Claude ước lượng quy mô yêu cầu trước rồi chọn đường đi.

### Một thay đổi nhỏ { #a-small-change }

Gõ cùng lệnh `/gin <request>`. Khi thay đổi đủ nhỏ, Claude giao nó cho `quick`, skill này triển khai và kiểm chứng mà không cần spec hay task (mặc định tối đa 5 file trong một module). Thay đổi quá lớn so với `quick` thì chuyển sang discuss.

### Tiếp tục sau khi nghỉ { #continuing-after-a-break }

Gõ `/gin` một mình để tiếp tục workflow của session, hoặc `/gin <id>` để nhận một epic hay workflow theo id. Một bead không phải epic bị từ chối, và câu trả lời nêu `/gin:execute <id>`.

### Thành viên nhóm ở cổng pull request { #a-team-member-at-a-pull-request-gate }

Ở chế độ nhóm, pull request của spec hoặc plan kết thúc lần chạy bằng URL của nó. Sau khi nó được merge, gõ `/gin <url>`. Claude kiểm tra pull request và ghi cổng. Xem [chế độ nhóm](guides/team.md).

---

## Các lệnh stage { #stage-commands }

Mỗi stage cũng là một lệnh riêng, và mỗi lệnh chỉ chạy một stage rồi dừng.

- `/gin:discuss <request>`: làm rõ yêu cầu và viết spec.
- `/gin:plan <topic>`: biến spec đã xác nhận thành các track và duyệt chúng.
- `/gin:execute`: chạy các track sẵn sàng; kèm một bead id thì chạy riêng bead đó.
- `/gin:ship`: merge, mở pull request, giữ, hoặc bỏ.
- `/gin:quick <change>`: làm một thay đổi nhỏ mà không cần spec hay task.
- `/gin:workflow`: đọc trạng thái và chạy stage kế tiếp.
- `/gin:progress`: hiển thị các task đang làm, sẵn sàng và bị chặn.

---

## Starter và hướng dẫn { #starters-and-guides }

- Dự án mới: [starter greenfield](starters/greenfield.md).
- Codebase legacy: [starter brownfield](starters/brownfield.md).
- Nhóm: [vai trò trong nhóm](roles.md).
