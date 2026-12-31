# Dùng gin-workflow trên Windows { #using-gin-workflow-on-windows }

Hướng dẫn này bao gồm việc cài đặt native, cấu hình, và sử dụng hằng ngày gin-workflow trên Windows 10 và Windows 11.

## Điều kiện tiên quyết { #prerequisites }

### PowerShell 7 { #powershell-7 }
`install.ps1` yêu cầu PowerShell 7 (`#requires -Version 7.0`), nên hãy cài `pwsh` thay vì Windows PowerShell 5.1:
```powershell
winget install Microsoft.PowerShell
```

### Python 3.11 { #python-311 }

Cài Python 3.11 trở lên từ python.org hoặc bằng winget. Các rule check import `tomllib`, vốn có từ 3.11, và `setup preset` cùng `setup doctor` nạp chúng. Launcher shim chạy `py -3` khi launcher `py` tồn tại và `python` trong các trường hợp khác, nên một trong hai phải nằm trên `PATH`:
```powershell
winget install Python.Python.3.12
```
CLI đã kèm sẵn bộ đọc YAML, nên không cần `pip install`.

Trong Claude Code, hãy cài từ marketplace thay cho `install.ps1`: `/plugin marketplace add giangdhwhtbr/gin-workflow`, rồi `/plugin install gin@gin-workflow-marketplace`. `bin/gin` của plugin là một script `sh`, và các git hook mà `gin hooks install` ghi ra chạy nó qua `sh`. Cả hai cần Git for Windows (xem bên dưới), thứ cung cấp `sh`. Plugin cũng kèm `bin/gin.cmd`. Dùng `install.ps1` cho các harness khác.

### Git for Windows { #git-for-windows }
Git for Windows cung cấp `sh`. Cài Git:
```powershell
winget install Git.Git
```

## Cấu hình môi trường { #environment-configuration }

### Developer Mode { #developer-mode }

Chỉ `install.ps1 -Link` tạo symbolic link. Tạo chúng mà không có quyền administrator đòi hỏi Developer Mode. Nếu không có nó, `-Link` in một cảnh báo và sao chép file thay thế:
1. Mở **Windows Settings** (`Win + I`).
2. Vào **System**, rồi **For developers**.
3. Chuyển **Developer Mode** sang **On**.

### Execution policy { #execution-policy }
Cho phép chạy script cục bộ trong PowerShell:
```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

### Line ending { #line-endings }
`.gitattributes` của repository đặt `LF` cho các file trong repository và `CRLF` cho `*.ps1`, `*.bat`, và `*.cmd`. Để ngăn Git chuyển đổi line ending trên toàn cục:
```powershell
git config --global core.autocrlf false
```

## Cài đặt { #installation }

Chạy `install.ps1` từ gốc của repository gin-workflow đã clone:

### Cài cho mọi nền tảng (Claude, Antigravity, Copilot, Codex, OpenCode) { #install-for-all-platforms-claude-antigravity-copilot-codex-opencode }
```powershell
pwsh -ExecutionPolicy Bypass -File .\install.ps1 -Platform all
```

### Cài cho một nền tảng { #install-for-one-platform }
```powershell
# For Claude Code
pwsh -ExecutionPolicy Bypass -File .\install.ps1 -Platform claude

# For Antigravity
pwsh -ExecutionPolicy Bypass -File .\install.ps1 -Platform antigravity

# For GitHub Copilot CLI
pwsh -ExecutionPolicy Bypass -File .\install.ps1 -Platform copilot
```

### Cài vào repository hiện tại { #install-into-the-current-repository }
```powershell
pwsh -ExecutionPolicy Bypass -File .\install.ps1 -Project .
```

### PATH { #path }
Trình cài đặt thêm `%USERPROFILE%\.local\bin` vào `PATH` của người dùng một lần. Mở một terminal mới để nhận thay đổi. Truyền `-NoModifyPath` để giữ nguyên `PATH`; khi đó trình cài đặt in ra thư mục cần thêm. `-Uninstall` gỡ mục đó.

Trình cài đặt cũng gỡ alias `gin` có sẵn của PowerShell (alias này chạy `Get-ComputerInfo`) để `gin` gọi tới launcher. Nó thêm một khối có đánh dấu vào `profile.ps1` trong `Documents\PowerShell` và `Documents\WindowsPowerShell`. `-NoModifyPath` cũng giữ nguyên các profile, còn `-Uninstall` gỡ khối đó. Khi profile không chạy, hãy gõ `gin.cmd` ([chi tiết](../reference/troubleshooting.md#gin-runs-get-computerinfo-in-powershell)).

## Thành viên team { #team-members }

Member của một repository team không cần các bước ở trên. Chạy script bootstrap phù hợp với nơi Claude Code chạy, rồi chạy `/gin:team-setup` trong Claude Code; [hướng dẫn team](team.md#join-it-member) liệt kê những gì script cài. `<tag>` là tag của bản release, ví dụ `v3.7.0`.

- Claude Code trên Windows: `gin-team.ps1`, trong Windows PowerShell 5.1 hoặc PowerShell 7. Script cài các công cụ còn thiếu bằng `winget`.

  ```powershell
  & ([scriptblock]::Create((irm https://raw.githubusercontent.com/giangdhwhtbr/gin-workflow/<tag>/scripts/bootstrap/gin-team.ps1))) -Yes
  ```

  Thêm `-Repository <path>`, `-Host <github|gitlab|gitea|codecommit>` hoặc `-DryRun` khi cần.

- Claude Code trong WSL Ubuntu 24.04 trở lên: `gin-team.sh`. Script cài các công cụ còn thiếu bằng `apt`.

  ```bash
  curl -fsSL https://raw.githubusercontent.com/giangdhwhtbr/gin-workflow/<tag>/scripts/bootstrap/gin-team.sh | bash -s -- --yes
  ```

  Thêm `--repository <path>`, `--host <github|gitlab|gitea|codecommit>` hoặc `--dry-run` khi cần.

## Theo dõi task { #task-tracking }

gin-workflow hỗ trợ hai backend theo dõi task:

1. Markdown, là lựa chọn mặc định. Nó không cần công cụ nào thêm và lưu task và epic dưới dạng `.planning/tasks/*.md`. `/gin:setup` hỏi bạn dùng backend nào và đề xuất Markdown theo mặc định.
2. Beads (`bd`). Ngoài team, tự cài các binary `bd` và `dolt` cho Windows và đặt chúng trên `PATH`. Member của team chạy [script bootstrap](#team-members) thay cho việc đó.

Skill `beads-migration` chuyển `.beads` sang `~/gin-beads/<name>` và liên kết ngược lại bằng một symlink, đó là cách repository gin-workflow giữ cơ sở dữ liệu của nó. Trên Windows, hãy dùng junction thay thế, `cmd /c mklink /J .beads %USERPROFILE%\gin-beads\<name>`, hoặc một bản sao thông thường của thư mục.

## Dùng hằng ngày { #daily-use }

Bên trong AI harness của bạn (Claude Code, Antigravity, và các harness khác), dùng các slash command:

- `/gin:setup`: khởi tạo `.agent-workflow/config.yaml`.
- `/gin:discuss`: khám phá requirement và viết spec.
- `/gin:plan`: biến spec thành plan triển khai, rồi tạo worktree và khởi tạo task.
- `/gin:execute`: triển khai thay đổi và xác minh bằng test.
- `/gin:review`: chạy các chu kỳ review độc lập.
- `/gin:ship`: đóng task và merge.

Từ một terminal PowerShell, gọi trực tiếp CLI:
```powershell
# Check current workflow state
gin state

# Record a gate
gin record requirement-confirmed --evidence "docs/specs/my-feature.md" --actor user

# Query tasks
gin task list
```

## Xác minh việc cài đặt { #verifying-the-installation }

Chạy smoke test để kiểm tra việc cài đặt, các launcher, và CLI:

```powershell
pwsh -ExecutionPolicy Bypass -File .\tests\install_smoke_test.ps1
```

Một lần chạy thành công thoát với mã 0.
CI chạy cùng smoke test này trên `windows-latest` cho mỗi push và pull request.

## Xử lý sự cố { #troubleshooting }

### `PermissionError: [WinError 32]` hoặc `[WinError 5]` { #permissionerror-winerror-32-or-winerror-5 }

gin-workflow thử lại các khóa file và việc thay thế file nguyên tử trên Windows. Nếu Windows Defender hoặc phần mềm diệt virus khác làm các lần chạy test chậm đi, hãy thêm một ngoại lệ thư mục cho thư mục `.planning/worktrees/` của repository trong Windows Security.

### `EventPersistenceError: cannot lock ...: file locking requires POSIX or Windows advisory file locking` { #eventpersistenceerror-cannot-lock-file-locking-requires-posix-or-windows-advisory-file-locking }

Chạy một bản build CPython có cung cấp module thư viện chuẩn `msvcrt`.

### `OSError: [WinError 1314]` khi tạo symlink { #oserror-winerror-1314-when-creating-a-symlink }

Bật Developer Mode trong Windows Settings, hoặc chạy PowerShell với quyền Administrator. Chỉ `install.ps1 -Link` tạo symlink; khi không tạo được, nó sao chép file và in một cảnh báo.
