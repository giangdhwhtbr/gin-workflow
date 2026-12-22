# Làm việc với Claude Code { #working-with-claude-code }

Giữ thiết lập cá nhân trong thư mục home và thiết lập của nhóm trong repository. Sau đó đổi context giữa các stage và cho mỗi session song song một worktree riêng. Hướng dẫn này bao gồm ba thói quen đó.

## Tùy biến cá nhân mà không ảnh hưởng nhóm { #personal-customization-without-affecting-the-team }

Mọi thứ bạn đặt trong repository sẽ được chia sẻ với nhóm sau khi commit. Mọi thứ trong thư mục home hoặc trong một file bị git bỏ qua chỉ nằm trên máy của bạn.

```mermaid
flowchart LR
  subgraph shared["Shared, committed to git"]
    A[".agent-workflow/config.yaml"]
    B["AGENTS.md and CLAUDE.md"]
    C[".planning/knowledge/"]
  end
  subgraph personal["Personal, never in a git diff"]
    D["~/.claude/CLAUDE.md"]
    E[".git/info/exclude"]
    F["/model and harness-override"]
    G["executables.local.yaml"]
  end
```

Dùng phía cá nhân cho những việc sau:

- `~/.claude/CLAUDE.md` chứa các chỉ dẫn mà Claude Code nạp trong mọi project, kể cả mọi worktree `.planning/worktrees/<id>`, nên không có gì rơi vào repository.
- `.git/info/exclude` bỏ qua các file nháp cá nhân trong repository mà không phải sửa `.gitignore` dùng chung.
- `/model` đổi model của session Claude Code của bạn. `gin setup harness-override --harness <name>` đặt một session override cho main harness, và `--clear` gỡ nó.
- `.agent-workflow/executables.local.yaml` ghi vị trí các CLI trên máy bạn khi chúng nằm ngoài `PATH`. File này bị git bỏ qua. Xem [cấu hình](../reference/config.md#executableslocalyaml).

Một `~/.claude/CLAUDE.md` trả lời bằng tiếng Việt và giữ nguyên phần văn bản kỹ thuật:

```markdown
## Response language

Reply in Vietnamese. Keep code, identifiers, file paths, commands, and log output verbatim.
```

Chia sẻ một bài học với nhóm qua `.planning/knowledge/` hoặc `bd remember`, không qua các file cá nhân. Bộ nhớ cá nhân nằm dưới `~/.claude/`.

## Vệ sinh context và thói quen làm việc theo session { #context-hygiene-and-session-habits }

Bắt đầu mỗi stage của vòng đời với một context nhỏ và liên quan. Một session dài mang các quyết định cũ vào công việc mới và tốn nhiều token hơn mỗi lượt.

- Chọn model trước khi chạy một skill của stage. Xem [Dùng AI hiệu quả](ai-strategy.md#model-and-effort-by-stage).
- Chạy `/clear` giữa các stage như `discuss`, `plan`, và `execute`. Mỗi stage đọc spec, plan, hoặc bead từ đĩa, nên không mất gì. Mỗi stage kết thúc bằng một dòng `Next: /clear, then <command>` cho biết cần gõ gì sau khi clear.
- File hooks do `install.sh` hoặc `install.ps1` tạo chạy `gin prime --hook` sau khi bắt đầu phiên, `/clear`, resume, hoặc compaction. Lệnh này đưa state card vào context: workflow, stage và các gate, spec và plan, các track sẵn sàng, câu hỏi còn mở, lệnh tiếp theo, và Beads memories. Một session chưa gắn với workflow nào sẽ nhận workflow làm gần nhất trong cùng thư mục, hoặc danh sách các workflow đang mở. Xem [`gin prime`](../reference/cli.md#gin-prime). Plugin chỉ cài từ marketplace không có hook này.
- Trước khi compaction, hook `PreCompact` chạy `gin prime --pre-compact`, yêu cầu bản tóm tắt giữ nguyên văn các quyết định và câu trả lời đã đưa ra trong chat.
- Card đã mang Beads memories, mỗi memory cắt ở 160 ký tự (`bd recall <key>` in toàn văn), nên không cần `bd prime` hay hook của `bd setup claude` khi bắt đầu phiên; `bd prime --no-memories` in phần tham chiếu lệnh Beads.
- `/gin:setup` đề xuất `autoCompactWindow: 200000` trong `~/.claude/settings.json` khi key này chưa có, để session compact ở khoảng 200K token thay vì gần cửa sổ 1M.
- Chạy `/compact` khi bạn tiếp tục trong cùng một stage và session đã dài ra.
- Tra cứu code bằng `codegraph explore "<symbols or question>"` trước khi grep. Xem [công cụ khuyến nghị](recommended-tools.md).
- Với các track không có `Human gate:`, in một goal bằng `gin goal --workflow-id <id>` và đưa nó cho `/goal`. Goal liệt kê các track đang mở theo thứ tự dependency và bỏ qua các track đang chờ con người.

`/model`, `/clear`, `/compact`, và `/goal` là các lệnh của Claude Code. Hành vi của chúng đến từ Claude Code, không phải từ gin-workflow.

## Chạy một workflow bằng /gin { #running-a-workflow-with-gin }

`/gin` giữ cuộc trao đổi discuss trong session chính của bạn, vì các câu hỏi và câu trả lời là của bạn. Phần việc nặng được chuyển ra khỏi session đó.

- Plan được một subagent soạn trong một context mới. Session của bạn chỉ nhận bản tóm tắt track và hỏi bạn duyệt.
- Các track chạy trong workflow `gin:run-tracks`, chạy các track bên ngoài session của bạn. Xem mục kế tiếp.
- Ở mỗi điểm dừng, `/gin` kết thúc bằng `Next: /clear, then /gin`. Chạy `/clear` rồi `/gin` để tiếp tục với context mới. Trạng thái nằm trên đĩa nên không mất gì.

Claude Code hỏi bạn cho phép mỗi lần chạy workflow. Lời nhắc này là bình thường.

Với `project.auto_execute: false`, `/gin` dừng khi orchestration xong, để bạn đọc plan và các track trước khi code thay đổi. Lần `/gin` sau bắt đầu ở execute và chạy nó. Thiết lập này được mô tả ở [cấu hình](../reference/config.md).

## Chạy execute như một workflow { #running-execute-as-a-workflow }

Trên Claude Code, `/gin:execute` không kèm tham số chạy các track sẵn sàng mà không cần người trong một lần chạy workflow. Claude Code hỏi bạn cho phép lần chạy đó, và lời nhắc này là bình thường. Một lần chạy bị dừng hoặc bị từ chối không được tiếp tục: lần `/gin:execute` kế tiếp bắt đầu lại từ `gin execute prepare` và chọn lại các track đã claim. Các lệnh nằm ở [`gin execute`](../reference/cli.md#gin-execute).

Đặt `"disableWorkflows": true` trong một file settings của Claude Code, hoặc `CLAUDE_CODE_DISABLE_WORKFLOWS=1` trong môi trường, để tắt đường này. Khi đó `/gin:execute` chạy vòng lặp trong session và nói lý do. `gin goal` với `/goal` vẫn dùng được.

## Chạy nhiều session song song { #running-several-sessions-in-parallel }

Cho mỗi session một worktree riêng ngay từ phút đầu. Một checkout chỉ có một `HEAD`, nên hai session trong cùng một checkout sẽ commit vào branch nào được chuyển tới sau cùng.

Đây là các quy ước, không có thiết lập workflow nào cưỡng chế chúng:

- Giữ main checkout ở base branch (`master` hoặc `main`). Không session nào đổi branch của nó.
- Tạo worktree của session trước khi `/gin:discuss` ghi spec, rồi mở Claude Code trong thư mục đó:
  ```bash
  git worktree add .claude/worktrees/<topic> -b feat/<topic> <base>
  ```
  Về sau `gin orchestrate` rẽ nhánh worktree của từng track từ `feat/<topic>` như thường lệ.
- Chạy các session nền hoặc theo lịch có sửa file trong một worktree, không bao giờ sửa trực tiếp tại chỗ.
- Nhớ những gì các worktree vẫn dùng chung: các branch (một branch chỉ được checkout trong một worktree tại một thời điểm), stash (không bao giờ chạy `git stash pop` trần), cơ sở dữ liệu Beads, và các plugin đã cài. Chạy `install.sh` sau khi một epic ship sẽ đổi các skill mà mọi session đang chạy sử dụng.
- Ship từng epic một. Merge vào base branch cần một checkout của nó, và hook `pre-push` chạy test suite ở mỗi lần push.

## Lệnh ship và `/ship` của Claude Code

Stage của gin là `/gin:ship`. Skill chạy `gin ship check`, đưa ra các lựa chọn, và chạy lựa chọn bạn chọn bằng một lệnh `gin ship` (xem [`gin ship`](../reference/cli.md#gin-ship)). Sau khi pull request của gin được merge, `gin ship close` dọn dẹp và đóng việc.

`/ship` là lệnh riêng của Claude Code và không chạy kiểm tra hay bước đóng việc nào của gin. Khi đã cài gin, `/ship` đầu tiên gõ trong một session in ra `Nothing started. /ship is a command built into Claude Code`; hãy gõ lại để chạy lệnh built-in.

Sau một pull request của gin trên GitHub ngoài team mode, `/steward` có thể theo dõi nó.
