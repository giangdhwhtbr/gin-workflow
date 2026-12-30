# Tham chiếu skill

Hầu hết skill là slash command: `/gin:<name>` (Claude Code) hoặc tương đương của harness, `/gin-qa:<name>` cho add-on QA, `/gin-ba:<name>` cho add-on BA. Trên Claude Code, các skill hỗ trợ của một stage không có trong menu `/`, còn các skill setup và skill dùng một lần chỉ chạy khi bạn tự gõ. Các harness khác không đổi. Trong OpenCode, gọi một skill theo id bằng `@<name>` (ví dụ `@plan`; `learn` là `@gin-learn`, như sáu skill chung khác, xem [Xử lý sự cố](troubleshooting.md#opencode-does-not-show-the-gin-skills)); các stage của lifecycle vẫn chạy qua CLI `gin`. Trong GitHub Copilot CLI, các skill được đăng ký dưới tên thuần (`setup`, `workflow`, `plan`, ...), như `copilot skill list` hiển thị.

## gin: các stage của lifecycle { #gin-lifecycle-stages }

Chạy chúng theo thứ tự cho một tính năng. `workflow` chọn stage kế tiếp giúp bạn.

| Skill | Mục đích | Kết thúc bằng |
|---|---|---|
| `discuss` | Làm rõ một yêu cầu thành design spec đã xác nhận trước mọi việc lập plan, task hay code. Thay đổi đi qua `quick` thì bỏ qua bước này | `requirement_confirmed` |
| `plan` | Biến spec đã xác nhận thành plan triển khai với các track đã định tuyến | `plan_approved`, rồi `orchestration_ready` ngoài team mode |
| `orchestrate` | Chỉ ở team mode: chạy `gin orchestrate` để phản chiếu plan thành các track Beads, xác định các provider route, và chuẩn bị workspace cô lập. Ngoài team mode, `plan` chạy lệnh này | `orchestration_ready` |
| `execute` | Triển khai và kiểm chứng các track sẵn sàng: mọi track không cần người trong một lần chạy workflow trên Claude Code, hoặc một track trong subagent native hoặc ngay trong session | track được đóng |
| `review` | Review một track đã xong, một tính năng lớn hoặc một nhánh, bằng reviewer độc lập hoặc tự kiểm tra theo mức rủi ro, trả về hai verdict `spec` và `code`, kèm review ledger tùy chọn. Chỉ phát hiện `CRITICAL` và `IMPORTANT` mới chặn | review được duyệt |
| `ship` | Chạy `gin ship check`, đưa ra các lựa chọn merge, PR, giữ hoặc bỏ, và chạy lệnh `gin ship` được chọn; sau khi pull request được merge, `gin ship close` đóng việc ([các bước](cli.md#gin-ship)) | `shipped` |

## gin: điểm vào và trạng thái { #gin-entry-points-and-status }

| Skill | Mục đích |
|---|---|
| `gin` | Bắt đầu hoặc tiếp tục một workflow từ một lệnh: ước lượng quy mô yêu cầu mới, gọi từng stage, và dừng ở nơi một người cần quyết định (chỉ Claude Code) |
| `workflow` | Điều hướng trạng thái hiện tại tới đúng một stage của lifecycle, hoặc chẩn đoán một workflow đang bị giữ |
| `quick` | Thay đổi nhỏ, rủi ro thấp không cần plan hay bead: xác nhận, triển khai, kiểm chứng theo rigor, báo cáo. Trong team mode, khi bắt đầu từ nhánh base, skill push `quick/<slug>`, mở pull request kèm các case bao phủ và dòng nhắc ship approval, rồi ghi comment `[gin quick]` lên một epic hoặc milestone đang active |
| `progress` | Báo cáo trạng thái task, blocker, waiver đang mở và công việc sẵn sàng kế tiếp mà không thay đổi gì; với milestone, nó liệt kê các epic bằng `task list --parent <milestone-id>` |
| `schedule` | Xếp hàng công việc đang mở mà agent tự hoàn thành được và chạy chúng không cần người ngay trong session trên Claude Code, kèm một `/goal` in ra để tiếp tục ([lệnh](cli.md#gin-schedule)) |
| `batch-discuss` | Soạn spec cho nhiều epic trong một lần chạy, hỏi các câu còn mở trong một danh sách, và ghi `requirement_confirmed` cho các epic bạn duyệt; cần Beads, layout legacy và không dùng team mode ([lệnh](cli.md#gin-batch)) |
| `batch-plan` | Soạn plan cho nhiều epic đã có spec được xác nhận trong một lần chạy, hỏi các câu còn mở trong một danh sách, ghi `plan_approved` cho các plan bạn duyệt và orchestrate từng plan; cùng điều kiện như `batch-discuss` ([lệnh](cli.md#gin-batch)) |
| `setup` | Cấu hình repository lần đầu và bảo trì setup khi được yêu cầu |

## gin: các skill hỗ trợ { #gin-supporting-skills }

Các stage nạp những skill này khi cần. Trên Claude Code chúng không có trong menu `/`, nên bạn không tự gọi chúng. `learn` là ngoại lệ và vẫn nằm trong menu.

| Skill | Mục đích |
|---|---|
| `debugging` | Tìm nguyên nhân gốc của lỗi, test thất bại hoặc build thất bại gặp trong một stage hoặc track trước khi sửa |
| `review-response` | Xử lý các phát hiện của review: kiểm chứng từng cái, rồi sửa, phản biện, hoãn hoặc làm rõ (trong ledger khi ledger bật) |
| `worktrees` | Phát hiện hoặc tạo một git worktree cô lập và, với `run_at: track`, kiểm tra baseline test sạch |
| `sdd` | Quy tắc stage cho `artifacts.layout: sdd`: change folder, REQ-ID, trace, spec review, archive ([hướng dẫn](../guides/sdd.md)) |
| `qa-track` | Quy tắc cho track được route tới provider role `qa`: skill gin-qa phù hợp, kiểm tra bằng gin-qa, và commit. File `session.md` của skill giữ các kiểm tra QA mà ship, review, `progress` và `quick` đọc |
| `team` | Quy tắc stage cho chế độ nhóm: danh tính, cổng được chứng minh bằng PR, khu vực và owner, claim, đồng bộ Beads ([hướng dẫn](../guides/team.md)) |
| `learn` | Ghi lại các quyết định và bài học lâu dài, và đối chiếu tri thức dự án khi ship |

## gin: setup và bảo trì { #gin-setup-and-maintenance }

Trên Claude Code, các skill này chỉ chạy khi bạn tự gõ, và Claude không tự khởi động chúng. Điều này cũng đúng với `schedule` ở bảng điểm vào, và với `explain` và `tech-doc` ở bảng tài liệu.

| Skill | Mục đích |
|---|---|
| `team-setup` | Thiết lập hoặc tham gia chế độ nhóm: thành viên, vai trò, khu vực, phê duyệt, quy ước, hook, Beads dùng chung |
| `migrate-specs` | Chuyển layout spec và plan `.planning` cũ sang layout SDD `docs/` |
| `beads-migration` | Chuyển thư mục `.beads` của repository vào `~/gin-beads/<name>` và tạo symlink ngược lại |
| `roadmap` | Biến bộ tech-doc hoặc một product brief thành roadmap đã xác nhận cùng các epic Beads phụ thuộc nhau, kèm hạn chót dự án và story point cho mỗi epic, do AI chấm và quy ra ngày làm việc theo tốc độ đã đo. Khi chạy lại, skill đối chiếu cả hai. Skill đề xuất cách làm việc của team (Foundation, Spec cadence, Build, Integration, Quality, Load) để PM xác nhận, đánh giá độ phức tạp của từng epic và báo cáo dự báo của `gin milestone list`. File có bảng `## Summary`, `Features:` và `Legacy:` cho mỗi epic, và bảng `## Legacy coverage` khi có `13-CAPABILITIES.md`; với layout SDD mỗi epic mang dòng `Capabilities:`. Lần chạy không kèm tham số đề xuất kế hoạch milestone cùng `Outcome:` và `Demo:` của từng milestone. `--milestone <id>` lập kế hoạch cho một milestone có ngày với lane riêng, ngày `Spec ready by:` và integration point. |
| `allocate` | Đề xuất, giao và tạo các prep task (`capture`, `mockup`, `spike`, `question`, `other`) dưới epic roadmap trước discuss, cho một epic hoặc một milestone (`--milestone <id>`); lead xác nhận một bảng trước, và lần chạy lại chỉ đề xuất phần khác biệt |
| `retro` | Ghi retro của một member trên một milestone đang mở thành comment `[gin retro]` trên bead milestone: member xem các epic của mình kèm estimate và số ngày thực tế, trả lời điều gì làm tốt, điều gì làm chậm, nên đổi gì, rồi xác nhận nội dung; chạy lại thì thêm comment mới và comment mới nhất có hiệu lực. Milestone chỉ `active` khi đã chạy `gin milestone kickstart` và tới ngày kickoff; trước đó skill hỏi chọn milestone. |
| `milestone-close` | Đóng một milestone trong một lần chạy: tổng hợp epic đã giao và còn mở, estimate, Outcome và Demo, và retro; các chỉ số ở mức team (completion, estimate accuracy, capacity used, velocity, say/do, days per point) so với milestone đã đóng trước đó; mọi epic còn mở chuyển sang milestone kế tiếp (theo ngày bắt đầu) kèm lý do lấy từ retro hoặc hỏi người chạy, và một quyết định; sau khi xác nhận, ghi comment `[gin close]`, đóng milestone, ghi `Result:` và thay đổi way of working vào file roadmap, ghi bài học vào knowledge record, và đặt estimate mới. Milestone chỉ `active` khi đã chạy `gin milestone kickstart` và tới ngày kickoff; trước đó skill hỏi chọn milestone. |

## gin: tài liệu { #gin-documentation }

| Skill | Mục đích |
|---|---|
| `write-doc` | Viết hoặc cập nhật một tài liệu độc lập (README, runbook hoặc guide, ADR, changelog) từ template của nó, và kiểm tra bằng `gin docs check` |
| `tech-doc` | Viết tài liệu kỹ thuật (tính năng, API, stack, kiến trúc, quy ước, testing, bảng thuật ngữ cho các thuật ngữ nghiệp vụ không phải tiếng Anh, tài liệu cơ sở dữ liệu `12-DATABASE.md` khi phạm vi có datastore, và danh mục capability `13-CAPABILITIES.md`) từ bằng chứng trong repository, hoặc đối chiếu lại các trang hiện có với code, chỉ khi được yêu cầu |
| `explain` | Viết một trang HTML tương tác giải thích một capability SDD hoặc một change đang mở: một đoạn tóm tắt ngắn, rồi các requirement, story, sơ đồ, và các thư mục asset theo ngày của nó; với `--legacy`, là mã legacy của một capability trong các app workspace `frozen` ([hướng dẫn](../guides/sdd.md#explaining-a-capability)) |

## gin-qa (add-on tùy chọn) { #gin-qa-optional-add-on }

Xem [QA](../guides/qa.md).

| Skill | Mục đích |
|---|---|
| `cases` | Viết hoặc cập nhật test case từ spec, mỗi case một file dưới `cases/<capability>/` của [QA home](../guides/qa.md#the-qa-home), truy vết tới REQ-ID |
| `e2e` | Viết, chạy và kiểm tra các Playwright spec cho các case `e2e` bằng cách khám phá ứng dụng đang chạy |
| `parity` | Chứng minh một capability được viết lại hoạt động như bản legacy bằng cách chạy cả hai trên cùng đầu vào, so sánh đầu ra, và đọc kết luận |
| `report` | Viết báo cáo HTML offline của các test case, kèm biểu đồ, bộ lọc và ảnh chụp e2e theo từng bước |
| `run` | Cùng tester đi qua các manual case của một capability, ghi từng kết quả, và tạo một bug bead liên kết với epic của case cho mỗi lỗi |
| `setup` | Thiết lập QA trong repository từ một buổi phỏng vấn: các guideline, `README.md` trong QA home, và một skill QA của dự án (`gin-qa-setup` trong OpenCode) |
| `tests` | Viết, chạy và kiểm tra test của các loại tự động đã khai báo ngoài e2e (`api`, `unit`, ...) trong test framework riêng của dự án |

Ở harness có subagent, `e2e` giao mỗi case cho agent `e2e-tester` của add-on ở model tầm trung và effort `low`.

## gin-ba (add-on tùy chọn) { #gin-ba-optional-add-on }

Các skill cho đầu vào của BA cho một capability, ghi vào các thư mục asset có tên ngày của nó với layout SDD, và `deliver` cho bản giao khách hàng. Không skill nào có CLI riêng. Xem [BA](../guides/ba.md).

| Skill | Mục đích |
|---|---|
| `capture` | Mô tả một feature hiện có từ screenshot trong `assets/<date>/legacy/`: các field, rule và câu hỏi mở theo từng màn hình trong `description.md` |
| `mockup` | Dựng một mockup HTML tương tác tự chứa tại `assets/<date>/mockup/index.html`, mỗi màn hình một section, sửa tới khi BA xác nhận |
| `deliver` | Dựng bản giao cho khách hàng từ living spec bằng `gin specs delivery`: soạn bản dịch, annotation trên screenshot, link và sơ đồ, để BA duyệt, rồi render trang và deck |

`capture` và `mockup` chỉ đặt `Confirmed: <date>` trong `description.md` sau khi BA xác nhận; discuss của SDD chỉ trích dẫn thư mục đã xác nhận. `deliver` không ghi thư mục asset: nó chỉ duyệt một item khi BA nói rõ, và không bao giờ sửa spec hay commit.

## Prompt templates { #prompt-templates }

Sao chép một prompt, thay các placeholder trong dấu ngoặc nhọn, rồi chạy trong harness của bạn. Các ví dụ dùng nhóm `shop-portal` bảy người của [starter brownfield](../starters/brownfield.md#the-scenario), nơi định nghĩa các thành viên, khu vực và phê duyệt.

Các track của epic migration phụ thuộc nhau như sau. Sau khi BA xác nhận spec, các QA case, backend API và frontend với mock chạy song song.

```mermaid
flowchart LR
  A["BA discuss"] --> B["QA cases"]
  A --> C["BE API"]
  A --> D["FE with mocks"]
  C --> E["FE integration"]
  D --> E
  C --> F["Legacy router"]
  B --> G["QA E2E and report"]
  E --> G
  F --> G
```

Mỗi stage cần model và effort nào được nêu trong [Dùng AI hiệu quả](../guides/ai-strategy.md#model-and-effort-by-stage).

### Setup và team { #setup-and-team }

`setup` (Tech Lead, một lần):

```text
/gin:setup
Stage: brownfield. Shape: fullstack. Workspace: yes.
Repositories: legacy/shop-portal (Struts, frozen), services/order-api and services/catalog-api (Spring Boot, Maven), apps/web-shop and apps/web-admin (React, npm), qa (automation), .beads (shared Beads database).
```

`team-setup` với tư cách lead:

```text
/gin:team-setup
Host: github. Commit convention: conventional.
Members: lan@example.com pm; an@example.com ba; binh@example.com be_lead; em@example.com and dung@example.com be_dev; hoa@example.com fe_lead and fe_dev; chi@example.com qe.
Areas: legacy legacy/shop-portal/** (read-only), api services/** led by be_lead, web apps/** led by fe_lead, qa qa/** led by be_lead.
Approvals: requirement_confirmed {all: [ba], any: [be_lead, fe_lead]}, plan_approved area_lead, ship {all: [qe], any: [be_lead, fe_lead]}, roadmap [pm, be_lead].
Permissions: milestone [pm].
```

`team-setup` với tư cách thành viên:

```text
/gin:team-setup
I am a member. My git email is <email>.
```

### Tài liệu và roadmap { #documentation-and-roadmap }

`tech-doc`:

```text
/gin:tech-doc whole repository
Entry points: web.xml and the Struts config. Database: Oracle. First modules to replace: catalog, cart, checkout.
```

`roadmap` (Lan, trên seat Premium):

```text
/gin:roadmap Goal: replace the catalog, cart and checkout JSP flows with the Spring Boot REST API and the React SPA.
Deadline: 2027-05-28.
Constraints: the Oracle schema stays; no downtime; each module cuts over behind the facade.
Non-goals: reporting screens.
```

`roadmap --milestone`, sau khi tạo milestone:

```bash
gin milestone create "M1 Catalog read path" --start 2026-11-10 --end 2026-11-28 --lanes 3
```

```text
/gin:roadmap --milestone <milestone-id>
Milestone goal: customers browse the catalog on the new API behind the facade.
Leave out: the cart and checkout epics.
```

### Spec, plan và thực thi { #spec-plan-and-execution }

`discuss` (An):

```text
/gin:discuss <epic-id>
Replace the catalog JSP flow. Describe the legacy edge cases and validation rules, and state what is out of scope.
```

`plan` (Binh, trên seat Premium):

```text
/gin:plan
Split the epic into single-area tracks, each with Area, Owner, Provider role, Model, Effort, and Files.
Track 1: Area qa, Repo qa, Owner chi@example.com, Provider role general, Files: Create cases/catalog/**. Cases for the catalog capability, one file per case.
Track 2: Area api, Repo services/catalog-api, Owner em@example.com, Provider role backend, Files: Create src/... Spring Boot API, facade, and parity tests.
Track 3: Area web, Repo apps/web-shop, Owner hoa@example.com, Provider role frontend, Files: Create src/... React UI against contract mocks.
Track 4: Area web, Repo apps/web-shop, Owner hoa@example.com, Dependencies: Track 2, Track 3, Files: Modify src/... Replace the mocks with real API calls.
Track 5: Area api, Repo services/order-api, Owner binh@example.com, Dependencies: Track 2, Files: Modify src/... Router cutover to the facade, opus and high.
Track 6: Area qa, Repo qa, Owner chi@example.com, Dependencies: Track 1, Track 4, Track 5, Provider role general, Files: Create e2e/catalog/... API tests, E2E, manual runs, and the HTML report.
Answer each TQ-<n> with the endpoint contract.
Bounded tracks run at sonnet and medium or haiku and low. Check the plan with gin team check-plan.
```

`orchestrate`:

```text
/gin:orchestrate
Create one track bead per track, including the QA tracks. Members claim a lane with gin team claim.
```

`execute`:

```text
/gin:execute
/gin:execute <track-bead-id>
Work test-first inside the track's Files. Stop and tell me if a change would leave the track's area.
```

### QA { #qa }

`/gin-qa:setup` (Chi, một lần):

```text
/gin-qa:setup
Case types: api, e2e, manual. The api type runs with <test command>. Bugs go to the epic as bug beads.
```

`/gin-qa:cases`:

```text
/gin-qa:cases catalog
Cover every requirement of the catalog spec and the legacy behaviors the new API must match.
```

`/gin-qa:tests`:

```text
/gin-qa:tests catalog --type api
```

`/gin-qa:parity`:

```text
/gin-qa:parity catalog
```

`/gin-qa:run` (tạo một bug bead bằng `gin-qa cases bug` cho mỗi manual case thất bại):

```text
/gin-qa:run catalog
```

`/gin-qa:e2e`:

```text
/gin-qa:e2e catalog
Base URL: <url>. Accounts come from environment variables <names>. Flows: browse, search, open a product.
```

`/gin-qa:report` (ghi báo cáo HTML):

```text
/gin-qa:report catalog
```

### Đóng và review { #close-and-review }

`ship`:

```text
/gin:ship
Epic: <epic-id>. Open a pull request; do not merge yet.
```

```text
/gin:ship <id-1> <id-2>
```
