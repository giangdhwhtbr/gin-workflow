# Dùng AI hiệu quả { #using-ai-effectively }

Chọn model yếu nhất mà vẫn làm được stage, chỉ tăng effort cho phần suy luận khó, và giao các stage tốn kém cho những người có nhiều quota AI nhất. Hướng dẫn này chỉ ra lựa chọn theo từng stage, một cách chia việc cho các seat không đồng đều, và cách tiếp tục làm việc khi hết quota.

Lời khuyên về model và effort là một quy ước. gin-workflow ghi lại `Model:` và `Effort:` của mỗi track trong plan và định tuyến theo chúng, nhưng không chọn thay bạn. Các tên lấy từ model catalog trong [cấu hình](../reference/config.md#models): `haiku`, `sonnet`, và `opus` cho model, `low`, `medium`, và `high` cho effort.

Trên Claude Code, chín skill của các stage tự đặt effort: `low` cho orchestrate, ship, và progress; `medium` cho execute, quick, và workflow; `high` cho discuss, plan, và review. Effort của skill thay effort của session cho lượt chạy stage đó; `CLAUDE_CODE_EFFORT_LEVEL` vẫn được ưu tiên hơn. Điều này đúng cả khi bạn gõ lệnh của stage lẫn khi Claude tự nạp stage. Các dòng `/gin:execute` bên dưới là route của developer subagent cho mỗi track, do các dòng `Model:` và `Effort:` của track đặt.

## Model và effort theo stage { #model-and-effort-by-stage }

Các stage đọc và ghi văn bản có cấu trúc chạy trên `sonnet`. Các stage cân nhắc đánh đổi trên toàn repository chạy trên `opus`. Công việc cơ học chạy trên `haiku` ở effort `low`.

| Stage | Model | Effort | Lý do |
|---|---|---|---|
| `/gin:setup` | `haiku` | `low` | Một buổi phỏng vấn điền các câu hỏi cố định; ít suy luận |
| `/gin:team-setup` | `haiku` | `low` | Ghi khối `team:` từ các câu trả lời bạn đã có |
| `/gin:tech-doc` | `sonnet` | `medium` | Đọc nhiều code, nhưng tóm tắt chứ không thiết kế |
| `/gin:roadmap` | `opus` | `high` | Chia mục tiêu thành các epic phụ thuộc nhau; chia sai tốn cả một milestone |
| `/gin:roadmap --milestone` | `sonnet` | `medium` | Chọn epic theo năng lực và blocker từ một danh sách cố định |
| `/gin:discuss` | `sonnet` | `high` | Biến câu trả lời thành spec; dùng `opus` cho một capability legacy có rủi ro |
| `/gin:plan` | `opus` | `high` | Quyết định track, area, owner, và route; mọi stage sau đều kế thừa nó |
| `/gin:orchestrate`, team mode | `haiku` | `low` | Phản chiếu plan vào bead; plan đã chứa các quyết định |
| `/gin:execute`, track ở `low` | `haiku` | `low` | Chỉnh sửa cơ học và boilerplate |
| `/gin:execute`, track ở `medium` | `sonnet` | `medium` | Một thay đổi có phạm vi rõ với spec rõ |
| `/gin:execute`, track ở `high` | `opus` | `high` | Công việc liên module, migration, bảo mật, hoặc đồng thời |
| `/gin:review` | `opus` | `high` | Reviewer yếu hơn tác giả sẽ bỏ sót lỗi |
| `/gin:ship` | `haiku` | `low` | Chạy lựa chọn merge đã chọn và đóng bead |
| `/gin-qa:setup` | `sonnet` | `medium` | Một buổi phỏng vấn ghi ra các QA guideline |
| `/gin-qa:cases` | `sonnet` | `medium` | Ánh xạ requirement thành case; cần cẩn thận, không cần thiết kế sâu |
| `/gin-qa:tests` | `sonnet` | `medium` | Viết test trong framework của bạn từ các case |
| `/gin-qa:run` | `haiku` | `low` | Dẫn tester đi qua các bước và ghi lại kết quả |
| `/gin-qa:e2e` | `sonnet` | `medium` | Khám phá ứng dụng đang chạy để viết spec |
| `/gin-qa:report` | `haiku` | `low` | Chạy `gin-qa report` và tóm tắt đầu ra |

`gin:agent-researcher` chạy trên `haiku` ở `low`: nó tìm code và trả về `file:line`. Nơi gọi cần một kiểm tra liên module thì truyền model mạnh hơn cho lần gọi đó.

Đặt model cho một track của plan trong các dòng `Model:` và `Effort:` của nó. Đổi model cho session của chính bạn bằng `/model` trong Claude Code, như [Làm việc với Claude Code](claude-workflow.md#context-hygiene-and-session-habits) mô tả.

## Phân bổ tài khoản của nhóm { #allocating-team-accounts }

Giao các seat Premium cho những stage mà một sai sót lan rộng, và các seat Standard cho những track song song có phạm vi rõ. Plan làm việc này thông qua `Owner:` của từng track.

Ví dụ là nhóm bảy người của [starter brownfield](../starters/brownfield.md#the-scenario) với hai seat Premium và năm seat Standard. Hạng seat là một quy ước của nhóm, không phải một thiết lập.

```mermaid
flowchart TD
  P["Plan track list"] --> Q{"Hard reasoning<br/>or high effort?"}
  Q -->|"yes"| PR["Premium seat<br/>lan or binh"]
  Q -->|"no"| ST["Standard seat<br/>an, em, dung, hoa, chi"]
  PR --> R1["roadmap, complex discuss, plan"]
  PR --> R2["opus or high tracks, reviews"]
  ST --> S1["bounded tracks at sonnet and medium"]
  ST --> S2["mechanical tracks at haiku and low"]
```

Các quy tắc giúp cách chia này vận hành tốt:

- Lan và Binh chạy `/gin:roadmap`, `plan`, các review, và các track `opus` hoặc `high`, như cutover legacy.
- An, Em, Dung, Hoa, và Chi chạy song song các track có phạm vi rõ, ở `sonnet` và `medium` hoặc `haiku` và `low`.
- Ghi `Owner:` của mọi track trong plan, để cách chia hiện rõ trong `gin team check-plan <plan>`.

## Làm thủ công khi hết quota AI { #working-manually-when-ai-quota-runs-out }

Khi hết quota, workflow vẫn tiếp tục từ dòng lệnh: bead, claim, worktree, rule, và gate đều là lệnh, không phải hành vi của model.

```mermaid
flowchart LR
  A["Quota out"] --> B{"Who?"}
  B -->|"one member"| C["team handoff"]
  C --> D["team takeover"]
  B -->|"everyone, plan approved"| E["gin orchestrate"]
  E --> F["claim, worktree,<br/>implement"]
  D --> F
  F --> G["task close"]
  G --> H["push and PR"]
  H --> I["team check --gate ship"]
```

### Bàn giao một track cho thành viên khác { #hand-a-track-to-another-member }

Assignee hiện tại hoặc area lead chạy một lệnh từ main checkout. Lệnh từ chối worktree còn thay đổi chưa commit, push branch và review ref, rồi giao lại bead. Với `--release`, bead quay về pool cho mọi thành viên:

```bash
gin team handoff <bead> <email>
```

Owner mới nhận track bằng một lệnh từ main checkout của clone của họ; lệnh fetch branch, tạo worktree của lane `.planning/worktrees/<epic>-<lane>`, fetch review ref, và claim lane:

```bash
gin team takeover <bead>
```

### Orchestrate bằng tay { #orchestrate-by-hand }

Nếu quota hết sau khi plan được duyệt và trước khi các track bead được tạo, hãy chạy [`gin orchestrate`](../reference/cli.md#gin-orchestrate). Lần chạy thứ hai chỉ tạo phần còn thiếu. Ở team mode, bỏ `--actor`, và với `team.beads_sync` hãy chạy `gin team sync` trước và sau lệnh.

```bash
gin orchestrate --plan <plan> --workflow-id <epic> --actor <id>
```

### Làm một track { #work-a-track }

1. Tìm và claim một bead.
   - Trong chế độ team, chạy `gin team deps`, `gin team ready`, và `gin team claim <bead>`. Claim ghi một lease lên mọi track đang mở của lane chứa bead và tạo worktree của lane.
   - Trong chế độ solo, chạy `gin task ready` và `gin task update <bead> --claim`.
2. Vào worktree: trong chế độ team, `gin team claim` đã tạo nó; nếu không, tạo worktree cho một branch mới bằng `gin worktree create <bead> <branch>`. Sau đó kiểm tra các track chặn đã merge.
   ```bash
   cd .planning/worktrees/<epic>-<lane>
   gin team deps --bead <bead>
   ```
3. Đọc `Files:` và `Interfaces:` của track trong plan, rồi liệt kê các rule áp dụng cho các path đó.
   ```bash
   gin rules --files <paths>
   ```
4. Viết test fail, làm cho nó pass, và commit. Hook `pre-commit` chạy `lint` và `typecheck`.
5. Với một track QA, làm các case bằng tay với CLI `gin-qa`.
   ```bash
   gin-qa cases plan <capability>
   gin-qa cases new <capability> --type <type> --title <title> --req <REQ-ID>
   gin-qa cases check
   gin-qa tests run --type <type>
   gin-qa e2e run
   gin-qa e2e check --run <folder>
   gin-qa cases result <TC-ID> <status> --run <ref>
   gin-qa cases bug <TC-ID> --actual "<text>" --run "<ref>"
   gin-qa report <capability>
   ```
   Chỉ dùng `gin-qa cases bug` cho một case thủ công thất bại. Nó tạo bug bead và ghi lại lần thất bại.
6. Đóng track. Ở rigor `easy` hoặc `standard`, những mức để `project.review_ledger` tắt:
   ```bash
   gin task close <bead> --reason "Tests pass; implemented manually"
   ```
   Ở rigor `strict`, một track cần review ledger đã được duyệt. Một peer review trong pull request có thể thay thế nó dưới dạng một waiver được ghi lại:
   ```bash
   gin task close <bead> --waive-review "AI quota exhausted; peer reviewed in PR #<num>" --actor <your-email> --reason "Tests and PR review passed"
   ```
7. Push `feat/<topic>-<lane>` sau mỗi track, rồi claim track kế tiếp của lane. Hook `pre-push` chạy `test` ở rigor `easy`, `test` và `build` ở `standard`, và `test`, `build`, và `e2e` ở `strict`. Với Beads dùng chung, chạy `gin team sync`.
8. Khi các track của lane đã đóng, mở một pull request cho lane và điền các trường `Plan:` và `Tracks:` của template với mọi track mà pull request giao, để `gin team deps` của đồng đội có thể resolve chúng.

### Kiểm tra gate ship { #check-the-ship-gate }

Khi mọi pull request của lane đã merge, kiểm tra gate và đóng epic.

```bash
gin team check <pr-url> --gate ship
gin task close <epic> --reason "All tracks merged"
gin worktree cleanup <epic>-<lane>
```

Xem [chế độ team](team.md) cho claim và gate, và [tài liệu tham chiếu CLI](../reference/cli.md) cho mọi tùy chọn.
