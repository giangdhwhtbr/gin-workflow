# Tùy biến template { #customizing-templates }

Ghi đè các template mà gin-workflow và gin-qa dùng để ghi, cùng các rule mà gin-qa tuân theo, để khớp với định dạng của nhóm bạn.

## Cách ghi đè hoạt động { #how-overrides-work }

gin-workflow tra cứu template theo thứ tự sau:

```mermaid
flowchart LR
  A["Command needs a template"] --> B{"Override in<br/>.agent-workflow/templates/?"}
  B -->|"yes"| C["Use the project override"]
  B -->|"no"| D["Use the plugin built-in default"]
```

Một lệnh cần template sẽ kiểm tra `.agent-workflow/templates/` ở gốc repository trước. Một file cùng tên ở đó sẽ thay thế bản mặc định có sẵn.

### Template có sẵn { #built-in-templates }

In bất kỳ template có sẵn nào bằng:

```bash
gin specs template <template-name>
```

Các template khả dụng:
- Spec, story, và roadmap: `spec.md`, `spec-delta.md`, `proposal.md`, `design.md`, `design-spec.md`, `user-story.md`, `epic.md`, `task.md`, `roadmap.md`, `tests.md`, `adr.md`, `specs-README.md`, `iteration.md`, `activity.md`, `state.md`, `use-case.md`
- Xuất SRS (`specs export`): `srs.html`, `srs-capability.html`
- Bản giao khách hàng (`specs delivery render`): `delivery.html`, `delivery-capability.html`
- Trang explain (`specs explain`): `explain.html`
- Tài liệu codebase (`/gin:tech-doc`): `codebase/<FILE>.md`, ví dụ `codebase/05-API.md`
- Quy ước của team: `team/pull_request_template.md`, `team/commit-msg`, `team/github-ci.yml`, `team/gitlab-ci.yml`

| Template | Được dùng bởi | File ghi đè |
|---|---|---|
| Roadmap | `/gin:roadmap` | `.agent-workflow/templates/roadmap.md` |
| Mô tả epic | `/gin:roadmap` | `.agent-workflow/templates/epic.md` |
| Mô tả bead track | `gin orchestrate` | `.agent-workflow/templates/task.md` |
| User story | `/gin:discuss` | `.agent-workflow/templates/user-story.md` |
| Design spec (layout legacy) | `/gin:discuss` | `.agent-workflow/templates/design-spec.md` |
| Proposal, spec delta, design, tests (layout SDD) | `specs new`, lệnh mà `/gin:discuss` chạy | `.agent-workflow/templates/proposal.md`, `spec-delta.md`, `design.md`, `tests.md` (không đánh số; `specs new` ghi chúng thành `01-proposal.md` và tiếp theo) |
| `spec.md` | `specs archive` (một capability mới) và `/gin:migrate-specs` | `.agent-workflow/templates/spec.md` |
| `specs-README.md` | `specs archive` và `specs migrate` | `.agent-workflow/templates/specs-README.md` |
| Mô tả thư mục asset (layout SDD) | `/gin:discuss` | `.agent-workflow/templates/iteration.md` |
| Sơ đồ activity và state (layout SDD) | `/gin:discuss` | `.agent-workflow/templates/activity.md`, `state.md` |
| Use case (layout SDD) | `/gin:discuss` | `.agent-workflow/templates/use-case.md` |
| Tài liệu SRS và chương (layout SDD) | `specs export` | `.agent-workflow/templates/srs.html`, `srs-capability.html` |
| Bản giao khách hàng và chương (layout SDD) | `specs delivery render` | `.agent-workflow/templates/delivery.html`, `delivery-capability.html` |
| Trang explain (layout SDD) | `specs explain` | `.agent-workflow/templates/explain.html` |
| `codebase/*` | `/gin:tech-doc` | `.agent-workflow/templates/codebase/<FILE>.md` |
| `team/*` | `gin team init` | `.agent-workflow/templates/team/<file>` |

## Template spec, story, và roadmap { #spec-story-and-roadmap-templates }

Để ghi đè một template, tạo thư mục `.agent-workflow/templates/` và đặt phiên bản của bạn vào trong. Ví dụ này ghi đè template spec và user story.

1. Tạo thư mục template:
   ```bash
   mkdir -p .agent-workflow/templates
   ```

2. Xuất template mặc định:
   ```bash
   gin specs template spec.md > .agent-workflow/templates/spec.md
   ```

3. Sửa `.agent-workflow/templates/spec.md`. Bạn có thể thêm các mục, checklist tuân thủ, hoặc hướng dẫn về asset:

   ```markdown
   # {{capability}}

   ## Purpose
   [Describe the business purpose and capability goals]

   ## Compliance & Security
   - GDPR / Data Privacy Level: [Standard | Sensitive]
   - Audit Logging Required: [Yes | No]

   ## Visual Assets & UI References
   Screenshots and wireframes are stored in `assets/`:
   <!-- Add diagrams or wireframe links here -->

   ## Requirements
   <!-- Living requirements will be appended or managed here -->
   ```

4. Tùy biến user story trong `.agent-workflow/templates/user-story.md`:
   ```bash
   gin specs template user-story.md > .agent-workflow/templates/user-story.md
   ```
   Định dạng ví dụ:
   ```markdown
   ### User Story: {{title}}
   AS A {{role}}
   I WANT TO {{action}}
   SO THAT {{benefit}}

   **Jira Ticket:** {{jira_id}}
   **Business Value:** [High | Medium | Low]

   #### Acceptance Criteria
   - [ ] Criteria 1
   ```

5. Xác minh việc ghi đè bằng cách chạy `gin specs template spec.md`. Nó in phiên bản của bạn từ `.agent-workflow/templates/spec.md`.

Các placeholder `{{...}}` trong `spec.md`, các file SDD, và các file `team/*` được các lệnh gin-workflow điền. Agent điền các template story, roadmap, và epic, nên các placeholder bạn tự đặt ở đó vẫn là văn bản để agent hoàn thành.

### Template xuất SRS { #srs-export-templates }

`gin specs export` điền `srs.html` một lần và `srs-capability.html` một lần cho mỗi capability. `srs.html` nhận `{{title}}`, `{{date}}`, `{{toc}}`, `{{chapters}}`, và các bảng `{{revisions}}`, `{{glossary}}`, `{{actors}}`, `{{nfr}}`, `{{business_rules}}`, `{{traceability}}`; [Xuất SRS](sdd.md#exporting-an-srs) nói mỗi bảng chứa gì. Bảng Sign-off là HTML thuần trong template, nên sửa dòng và cột của nó ở đó. Danh sách contents chỉ link tới một phần khi `id` của phần đó (`revisions`, `signoff`, `glossary`, `actors`, `nfr`, `business-rules`, `traceability`) còn trong template. `srs-capability.html` nhận `{{cap}}` (anchor của chương), `{{capability}}`, `{{purpose}}`, `{{use_cases}}`, `{{diagrams}}`, `{{requirements}}`, và `{{assets}}`: đổi thứ tự chúng để đổi thứ tự trong chương, hoặc xóa một placeholder cùng heading của nó để bỏ phần đó. Mỗi placeholder được điền một lần, nên `{{...}}` viết trong spec giữ nguyên là văn bản, và comment được bỏ khỏi cả hai template. `{{mermaid}}` trong `srs.html` chứa thư viện Mermaid nhúng sẵn, và rỗng khi trang không có sơ đồ. Một template ghi đè giữ script CDN và không có `{{mermaid}}` chỉ vẽ được sơ đồ khi có mạng. Một `srs-capability.html` bị ghi đè không hiển thị use case cho đến khi nó thêm `{{use_cases}}`; xem [Use case](sdd.md#use-cases).

Đặt logo, tên khách hàng, và phần giới thiệu sản phẩm trên trang bìa của `srs.html`:

```html
<section class="cover">
  <img class="logo" src="docs/brand/logo.png" alt="Acme">
  <h1>{{title}}</h1>
  <p class="customer">Prepared for Example Corp</p>
  <p class="brief">One paragraph on what the product does and for whom.</p>
  <p class="date">{{date}}</p>
</section>
```

Một `src` tương đối trong template được đọc từ gốc repository và nhúng vào file xuất ra; khi file không tồn tại, nằm ngoài repository hoặc không phải ảnh, `specs export` thoát với mã 1 và nêu tên file đó.

### Template bản giao { #delivery-templates }

`gin specs delivery render` điền `delivery.html` một lần và `delivery-capability.html` một lần cho mỗi capability. `delivery.html` nhận `{{title}}`, `{{date}}`, `{{switch}}` (công tắc ngôn ngữ, rỗng khi chỉ có một ngôn ngữ), `{{history}}` (bảng lịch sử revision), `{{toc}}`, `{{chapters}}`, và `{{mermaid}}`. `delivery-capability.html` nhận `{{cap}}` (anchor của chương), `{{capability}}`, `{{purpose}}`, `{{screens}}`, `{{use_cases}}`, `{{diagrams}}`, và `{{requirements}}`: đổi thứ tự chúng để đổi thứ tự trong chương, hoặc xóa một placeholder cùng heading của nó để bỏ phần đó. Như các template SRS, mỗi placeholder được điền một lần, comment bị bỏ, và một `src` tương đối được đọc từ gốc repository rồi nhúng vào. [Giao cho khách hàng](sdd.md#delivering-to-a-customer) nói mỗi phần chứa gì.

### Template trang explain { #explain-page-template }

`gin specs explain` điền `explain.html` một lần. Nó nhận `{{title}}`, `{{kind}}` (`capability` hoặc `change`), `{{date}}`, `{{nav}}` (mỗi phần có nội dung một link), và `{{sections}}` (mỗi phần một `<section class="tab">`, theo thứ tự Overview, Requirements, Stories, Diagrams, Mockups and images). `{{mermaid}}` chứa thư viện Mermaid nhúng sẵn và rỗng khi trang không có sơ đồ. Script của template có sẵn hiển thị phần được nêu trong URL hash, lọc các thẻ requirement, mở ảnh trong trình xem ảnh, và gửi screen id tới mockup nhúng; hãy giữ nó khi đổi giao diện trang. Như các template SRS, mỗi placeholder được điền một lần, comment bị bỏ, và một `src` tương đối được đọc từ gốc repository rồi nhúng vào.

`## Constraints` của template roadmap có hai dòng mà `gin milestone list` đọc: `- Deadline: YYYY-MM-DD`, hạn chót của dự án mà dự báo được so với, và `- AI capacity: <n> ...`, có số nguyên đứng đầu là số lane mặc định. Hãy giữ cả hai bullet khi ghi đè template; chữ tự do sau con số bị bỏ qua.

Mục `## Way of working` của template (Foundation, Spec cadence, Build, Integration, Quality, Load) được điền bởi `/gin:roadmap` không kèm tham số, từ `references/way-of-working.md` của skill, và giữ nguyên khi chạy lại. Mỗi khối `## Milestone:` bắt đầu bằng `Spec ready by:` và một khối `Integration point:` (Integrates, Flags on, E2E scope, Exit criteria) do `/gin:roadmap --milestone` ghi. Roadmap không có các dòng này vẫn hợp lệ. Các track bead do `gin orchestrate` tạo lấy mô tả từ `task.md`, với các dòng nhãn `Plan:`, `Files:`, `Route:`, `Acceptance:` và `Notes:`. Epic roadmap mang dòng `Complexity:` (`low`, `medium` hoặc `high`) trong cả file roadmap lẫn mô tả bead `epic.md`.

`/gin:roadmap` điền mục `## Summary`, các dòng `Outcome:` và `Demo:` của mỗi milestone khi có kế hoạch milestone, các dòng `Features:` và `Legacy:` của mỗi epic, và mục `## Legacy coverage` khi có `13-CAPABILITIES.md`. Template `epic.md` đưa các dòng `Features:` và `Legacy:` vào mô tả bead của epic. Một template override của cả hai mà thiếu các dòng này vẫn hoạt động bình thường, không có chúng.

## Guideline và trường của test case { #test-case-guidelines-and-fields }

Add-on gin-qa được tùy biến qua file guidelines (`guidelines.md` trong [QA home](qa.md#the-qa-home)) và các trường metadata bổ sung.

### File guidelines { #the-guidelines-file }

`/gin-qa:setup` ghi `guidelines.md` trong QA home từ một buổi phỏng vấn; nếu chưa có, `/gin-qa:cases` tạo file từ template ở lần dùng đầu. Agent đọc file này trước khi soạn test case, và các rule của nó ghi đè mặc định.

Sửa `guidelines.md` trong QA home để tùy biến:
- Language: Ép buộc các bước test bằng tiếng Việt, tiếng Anh, hoặc song ngữ.
- Types: các loại case đang dùng, mỗi loại một dòng ``- `<type>`: <what it covers>`` dưới `## Types`, được kiểm tra bởi [`gin-qa cases check`](../reference/cli.md#gin-qa-cases-check).
- Manual runs và bugs: tham chiếu lần chạy mà `/gin-qa:run` đề xuất (`## Manual runs`), và liệu một bug có cần tham chiếu tracker bên ngoài hay không (`## Bugs`).
- Extra fields: Khai báo các tag metadata riêng của nhóm.
- End-to-end rules: Định nghĩa cơ chế đăng nhập (như `storageState`), fixture người dùng test, hoặc chiến lược locator.

Ví dụ `guidelines.md`:
```markdown
# Test case guidelines

Rules for writing test cases in this repository:
- Language: English
- One user action per step.
- Priority: critical | high | medium | low.

## Types
- `e2e`: browser flows.
- `api`: API and service tests.
- `manual`: walked by a tester.

## Extra Fields
- Jira: JIRA-NNNN ticket reference
- Severity: Blocker | Critical | Major | Minor
- Component: Frontend | Backend | PaymentGateway
- Automated: Yes | No

## E2E Rules (`/gin-qa:e2e`)
- Playwright: @playwright/test 1.49 or later.
- Authentication: Reuse authentication state from `playwright/.auth/user.json`.
- Locators: Always prefer `page.getByRole(...)` or `page.getByLabel(...)`.
```

### Trường bổ sung { #extra-fields }

Parser của gin-qa giữ mọi dòng trường khác trong header của một case. Agent thêm các trường bổ sung được khai báo trong guidelines của bạn khi nó viết test case. Viết chúng thành các dòng `- **Key:** value`; dạng thuần `Key: value` cũng được parse. Tên file đặt loại, nên case không có dòng `Type:`:

```markdown
# TC-AUTH-005: Lockout after 5 failed login attempts

- **REQ:** REQ-AUTH-003@8f2d1e0a
- **Priority:** high
- **Jira:** PROJ-1024
- **Severity:** Critical
- **Component:** Authentication
- **Automated:** Yes

**Preconditions:**
- User account `test@example.com` exists and is active.

**Test data:**
- User: `test@example.com`, password in environment variable `E2E_TEST_PASSWORD`

**Steps:**
1. Navigate to `/login`
2. Submit invalid password 5 consecutive times

**Expected:**
- Account is locked for 15 minutes
- Notification email is sent to `test@example.com`
```

Lưu thành `cases/auth/TC-AUTH-005-lockout.e2e.md` trong QA home.

`gin-qa cases export --format json` liệt kê mọi trường tùy chỉnh (`Jira`, `Severity`, `Component`, và các trường khác) dưới `fields` trong đầu ra JSON. `Result`, `Run`, và `Bug` được dành riêng cho `gin-qa cases result`. `REQ`, `Source`, `Priority`, và `Type` giữ ý nghĩa riêng và không nằm trong `fields`.

## Evidence fixture end-to-end { #the-end-to-end-evidence-fixture }

`gin-qa e2e init`, lệnh mà `/gin-qa:e2e` chạy, sao chép fixture vào `e2e/evidence.ts` trong QA home. File này thuộc về repository của bạn, nên cứ thoải mái sửa, nhưng hãy giữ nguyên cấu trúc của `result.json` mà nó ghi: `gin-qa e2e check` và `gin-qa e2e export` đọc file đó.

Template Playwright config được sao chép theo cách tương tự: `gin-qa e2e init` chỉ ghi `playwright.config.ts` khi thư mục Playwright chưa có `playwright.config.*`. Đó là thư mục `e2e` của QA home, hoặc gốc repository với thiết lập cũ ở gốc. File được ghi là của bạn để sửa.
