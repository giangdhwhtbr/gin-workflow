# Agent là thành viên nhóm { #agents-as-team-members }

Một agent làm việc trong dự án của bạn là một thành viên nhóm, có tài khoản, email git và role riêng. Trang này chỉ cách thêm agent mà không trao cho nó hai cổng thuộc về con người. Cần có [chế độ team](team.md).

## Các cổng ở lại với con người { #gates-that-stay-with-people }

`requirement_confirmed` và `ship` ở lại với con người khi config chỉ nêu những role mà con người giữ. Config dưới đây là một ví dụ: `requirement_confirmed` cần một `ba`, `ship` cần một `qe`, và agent duy nhất không giữ role nào trong hai role đó.

```yaml
team:
  host: github
  members:
    an@example.com: {roles: [ba], login: an-ba}
    lan@example.com: {roles: [qe], login: lan-qe}
    binh@example.com: {roles: [be_dev], login: binh-dev}
    be-agent@example.com: {roles: [be_lead, be_dev], login: gin-be-agent, agent: true}
  areas:
    backend: {paths: ["services/**"], lead: be_lead, roles: [be_dev]}
  approvals:
    requirement_confirmed: {capability: [ba]}
    plan_approved: area_lead
    ship: [qe]
```

Khóa `agent: true` chỉ gắn nhãn cho thành viên. Không cổng nào đọc nó, và gin không từ chối một cổng chỉ vì người thực hiện là agent. Agent được duyệt gì phụ thuộc vào role bạn trao cho nó và các chính sách bạn viết.

Cổng không có chính sách thì không kiểm tra người duyệt. gin ghi cổng đó theo email git của session, mà session tự khai email này, nên mọi thành viên, kể cả agent, đều ghi được cổng. [Mục chính sách](#a-policy-for-every-gate) chỉ cách đóng lỗ hổng này.

## Một tài khoản host cho mỗi agent { #one-host-account-per-agent }

Cấp cho mỗi agent một tài khoản riêng trên host, rồi thêm vào `team.members` với tài khoản đó làm `login` và `agent: true`. Trên `codecommit`, thành viên còn cần `aws_identity`, và `login` vẫn bắt buộc. Các khóa của member nằm trong [config](../reference/config.md#team).

gin không đọc token nào. Session của agent dùng phiên đăng nhập riêng của CLI host: `gh auth login`, `glab auth login`, `gt auth login --host <instance URL>`, hoặc `aws configure` hay `aws sso login`. Đừng dùng chung tài khoản của một người cho agent, vì khi đó host không phân biệt được ai đã duyệt. gin từ chối hai thành viên có cùng `login`.

## Một danh tính git cho mỗi session { #a-git-identity-per-session }

Session hành động như thành viên có email trùng `git config user.email` của nó. Đặt email của agent ngay trong checkout nơi nó làm việc:

```bash
git config user.email be-agent@example.com
```

Không dùng `--global`, nếu không mọi session trên máy đó sẽ hành động như agent. Git lưu thiết lập này trong config của repository, nên các worktree của cùng một bản clone dùng chung. Hãy cho mỗi agent một bản clone riêng.

`gin team whoami --format json` in `agent` cho thành viên mà session đang đóng vai, nên bạn kiểm tra được danh tính trước khi agent bắt đầu. Khóa này nằm trong [đầu ra JSON](../reference/json.md#gin-team-whoami-format-json).

## Chính sách cho mọi cổng { #a-policy-for-every-gate }

Viết chính sách cho `requirement_confirmed`, `plan_approved` và `ship`, và nêu những role mà con người giữ. Config ở trên làm đúng điều này. Chính sách cũng có thể là `host`, khi đó việc duyệt do branch protection của host đảm nhiệm. Với `host`, mọi thành viên, kể cả agent, đều có thể waive `requirement_confirmed` và `plan_approved`, và doctor không cảnh báo. Với hai cổng dành cho con người, hãy nêu role ([quy tắc waive](team.md#approval-policies)).

Khi `team.members` có agent, `gin setup doctor` thêm một cảnh báo vào danh sách việc cần làm trong hai trường hợp, và không làm hỏng kiểm tra nào:

- `requirement_confirmed` hoặc `ship` không có chính sách.
- Mọi thành viên giữ một role của chính sách đó đều là agent.

Cảnh báo không phủ trường hợp một danh sách role mà cả người lẫn agent cùng giữ, ví dụ `[lead, bot]`. Ở đó agent có thể tự duyệt một mình. Đừng đưa tài khoản agent vào các role của `requirement_confirmed` và `ship`.

`gin team pending --format json` liệt kê các role mà mỗi pull request đang chờ còn cần, trong `missing_roles`. Xem [đầu ra JSON](../reference/json.md#gin-team-pending-format-json).

## Các cổng hợp với agent { #gates-that-suit-an-agent }

Duyệt kế hoạch bởi agent là area lead, review từng track và công việc theo lane hợp với agent. Đây là quy ước của team: gin chỉ thực thi các chính sách, không thực thi gì thêm.

- `plan_approved: area_lead` cho phép agent giữ role `lead` của area duyệt pull request kế hoạch của area đó. Tác giả pull request không tự duyệt được.
- Agent trong lane review từng track. Lead hoặc role duyệt khác review pull request của lane ([chế độ team](team.md#what-changes-in-each-stage)).
- Công việc theo lane là các track của một lane, do một thành viên làm trong một worktree.

Hãy để một người giữ `requirement_confirmed` và `ship`. Họ quyết định sản phẩm làm gì và khi nào phát hành.

## Chạy lane không cần người trông { #unattended-lane-runs }

Agent chạy một lane không cần người trông bằng `gin team claim`, rồi `gin goal` trong một session Claude Code. Trong bản clone của agent, với tư cách thành viên agent:

```bash
gin team claim <bead>
gin goal --workflow-id <epic> --lane <lane>
```

`gin team claim` lấy lease cho lane và tạo worktree của lane. `gin goal` in một `/goal` của Claude Code cho các track còn mở của lane, với điều kiện mà agent chứng minh bằng lệnh. Claim lại để gia hạn lease, thời hạn là `team.claim_ttl_hours`. Quy tắc của goal nằm ở [`gin goal`](../reference/cli.md#gin-goal), của claim ở [`gin team`](../reference/cli.md#gin-team).

## Session Claude Code theo lịch { #scheduled-claude-code-sessions }

Hãy chạy lane trong một session Claude Code trên máy do team của bạn quản lý. gin chưa từng chạy trong một cloud session theo lịch, nên trang này không gọi đó là cách đã hoạt động. Các dữ kiện dưới đây lấy từ tài liệu Claude Code, đọc ngày 2026-12-04.

- Một scheduled task chạy như một cloud session trên hạ tầng do Anthropic quản lý. Nó clone mỗi repository được chọn từ default branch ở đầu mỗi lần chạy, và dùng các skill được commit trong thư mục `.claude/` của repository. Xem [routines](https://code.claude.com/docs/en/routines).
- Plugin cài trên máy của một thành viên, ở phạm vi user hoặc local, không có trong cloud session. Tài liệu mô tả cách thêm plugin vào tài khoản claude.ai để plugin dùng được ở đó, và gin chưa được thử theo cách này. Xem [cài plugin](https://code.claude.com/docs/en/plugins/install).
- Công cụ không được cài sẵn, như CLI `gin`, mặc định không có mặt. Tài liệu bảo cài các công cụ đó bằng setup script của cloud environment, và gin chưa được cài theo cách này. Xem [cloud environments](https://code.claude.com/docs/en/cloud-environments).
- Scheduled task clone từ GitHub. Tài liệu Claude Code nói scheduled task cần quyền truy cập GitHub để clone repository, nên team dùng host khác không nên trông cậy vào chúng.
