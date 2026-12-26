# Đầu ra JSON

Key chỉ được thêm, không bao giờ đổi tên hay xóa. Script đọc một key sẽ tiếp tục chạy qua các bản phát hành; chỉ đọc những key cần dùng và bỏ qua phần còn lại.

Mỗi mục bên dưới liệt kê mọi key mà một lệnh in ra với `--format json` hoặc `--json`. Đường dẫn nối các key của object bằng `.`. Danh sách object kết thúc bằng `[]`, rồi đến các key của từng phần tử. Một dòng kết thúc bằng `.*` đại diện cho map có key là dữ liệu, như email của member. Key ghi "chỉ có" thì vắng mặt trong các trường hợp khác. Ngày là chuỗi `YYYY-MM-DD`. Các lệnh được mô tả trong [CLI](cli.md).

## `gin state --format json`

| Key | Kiểu | Ý nghĩa |
|---|---|---|
| `stage` | chuỗi | Stage kế tiếp cần chạy: `discuss`, `plan`, `orchestrate`, `execute`, `ship`, hoặc `progress` khi quyết định là `hold` hoặc `complete`. |
| `decision` | chuỗi | `route` khi đã có stage kế tiếp, `hold` khi có thứ chặn workflow, `complete` khi đã ship. |
| `harness` | chuỗi | Harness chính, hoặc chuỗi rỗng khi chưa đặt. |
| `is_session_harness_override` | boolean | True khi session này chạy trên harness khác với harness đã cấu hình. |
| `original_harness` | chuỗi hoặc null | Harness đã cấu hình khi session ghi đè nó, ngược lại là null. |
| `catalog` | object hoặc null | Các model và effort mà harness chính nhận; null khi chưa có harness. |
| `catalog.harness` | chuỗi | Harness mà catalog thuộc về. |
| `catalog.models` | mảng của chuỗi | Tên các model của harness. |
| `catalog.efforts` | mảng của chuỗi | Các mức effort của harness. |
| `gates` | object | Trạng thái của từng gate trong lifecycle. |
| `gates.requirement_confirmed` | chuỗi | `satisfied`, `unmet`, `unknown`, hoặc `waived(<reason>)`. |
| `gates.plan_approved` | chuỗi | Cùng các giá trị với `requirement_confirmed`. |
| `gates.orchestration_ready` | chuỗi | Cùng các giá trị với `requirement_confirmed`. |
| `gates.implementation_complete` | chuỗi | Cùng các giá trị với `requirement_confirmed`. |
| `gates.shipped` | chuỗi | Cùng các giá trị với `requirement_confirmed`. |
| `epic` | chuỗi hoặc null | Epic do `orchestration-ready` ghi lại, ngược lại là null. |
| `evidence` | mảng của chuỗi | Các dữ kiện đứng sau quyết định, ví dụ `requirement_confirmed=false`. |
| `remedies` | mảng của chuỗi | Việc cần làm với một `hold`; rỗng trong các trường hợp khác. |
| `project` | object | Các thiết lập dự án đang có hiệu lực. |
| `project.stage` | chuỗi | Giai đoạn dự án: `greenfield`, `brownfield`, hoặc `legacy`. |
| `project.shape` | chuỗi | Hình dạng dự án: `frontend`, `backend`, `fullstack`, hoặc `library`. |
| `project.monorepo` | boolean | True khi repository có nhiều package. |
| `project.rigor` | chuỗi | Preset rigor: `easy`, `standard`, hoặc `strict`. |
| `project.stack_intent` | chuỗi | Stack mà team dự định dùng; rỗng khi chưa đặt. |
| `project.packages` | mảng | Các mục package của `project.packages` đúng như đã viết trong cấu hình. |
| `project.worktree` | chuỗi | Có chạy công việc trong worktree hay không: `never`, `parallel`, hoặc `always`. |
| `project.review` | chuỗi | Cách review các track: `self_check` hoặc `independent`. |
| `project.review_ledger` | boolean | True khi review ledger đang bật. |
| `project.parity_proof` | chuỗi | Parity chưa được chứng minh có chặn `gin ship` hay không: `off`, `warn`, hoặc `block`. |
| `project.qa_check` | chuỗi | Lần kiểm tra case QA thất bại có chặn `gin ship` hay không: `off`, `warn`, hoặc `block`. |
| `project.auto_execute` | boolean | True khi `/gin` bắt đầu thực thi ngay sau bước orchestrate. |
| `project.max_cycles` | số nguyên | Số chu kỳ review tối đa của một track. |
| `project.run_at` | chuỗi | Nơi chạy verification: `track`, `push`, hoặc `host`. |
| `project.quick_max_files` | số nguyên | Số file tối đa một thay đổi `/quick` được chạm tới. |
| `project.max_questions` | số nguyên | Số câu hỏi tối đa của một vòng clarify. |
| `project.layout` | chuỗi | Layout artifact: `legacy` hoặc `sdd`. |
| `project.spec_review` | chuỗi | Cách review spec: `chat` hoặc `pr`. |
| `project.verify_commands` | object | Các verify check đã cấu hình. |
| `project.verify_commands.lint` | chuỗi | Lệnh lint; chỉ có khi đã cấu hình. |
| `project.verify_commands.typecheck` | chuỗi | Lệnh typecheck; chỉ có khi đã cấu hình. |
| `project.verify_commands.test` | chuỗi | Lệnh test; chỉ có khi đã cấu hình. |
| `project.verify_commands.build` | chuỗi | Lệnh build; chỉ có khi đã cấu hình. |
| `project.verify_commands.e2e` | chuỗi | Lệnh test end-to-end; chỉ có khi đã cấu hình. |
| `project.team` | object | Tóm tắt team mode; luôn có. |
| `project.team.enabled` | boolean | True khi repository có khối `team:`. |
| `project.team.host` | chuỗi hoặc null | Git host (`github`, `gitlab`, ...); null khi team mode tắt. |
| `project.team.me` | object hoặc null | Member có email khớp `git config user.email`; null khi team mode tắt hoặc email không phải member. |
| `project.team.me.email` | chuỗi | Email của member. |
| `project.team.me.roles` | mảng của chuỗi | Các role của member. |
| `project.team.me.areas` | mảng của chuỗi | Các area mà member làm việc. |
| `project.team.me.technical` | boolean | True khi member là lead của một area hoặc giữ một role trong `roles` của area. |
| `project.team.permissions` | object | Các role được phép cho từng permission; chỉ có khi team mode bật. |
| `project.team.permissions.*` | mảng của chuỗi | Một mục cho mỗi tên permission, như `milestone`, kèm các role của nó. |
| `workspace` | object hoặc null | Workspace mà repository thuộc về; null ngoài workspace. |
| `workspace.root` | chuỗi | Đường dẫn tuyệt đối của gốc workspace. |
| `workspace.current_repo` | chuỗi hoặc null | Đường dẫn trong manifest của repository con mà lệnh chạy trong đó; null ở gốc. |
| `workspace.current` | object hoặc null | Mục manifest của repository con đó; null ở gốc. |
| `workspace.current.path` | chuỗi | Đường dẫn của repository con. |
| `workspace.current.shape` | chuỗi | Shape của repository con. |
| `workspace.current.checks` | object | Các verify check của repository con. |
| `workspace.current.checks.*` | chuỗi | Một mục cho mỗi tên check, kèm lệnh của nó. |
| `workspace.repos` | mảng của object | Mọi repository trong manifest. |
| `workspace.repos[].path` | chuỗi | Đường dẫn repository. |
| `workspace.repos[].shape` | chuỗi | Shape của repository; rỗng khi chưa đặt. |
| `workspace.repos[].frozen` | boolean | True với repository chỉ để đọc. |
| `workspace.repos[].present` | boolean | True khi repository đã được clone. |
| `workspace.repos[].branch` | chuỗi hoặc null | Branch đang checkout; null khi chưa clone. |
| `warnings` | mảng của chuỗi | Cảnh báo về cấu hình, event log, hoặc tracker. |
| `recent_quick` | mảng của object | Năm thay đổi `/quick` gần nhất của workflow. |
| `recent_quick[].timestamp` | chuỗi | Thời điểm ghi nhận thay đổi (UTC). |
| `recent_quick[].evidence` | chuỗi | Evidence được ghi cùng. |
| `review_waivers` | mảng của object | Các track được đóng mà không review. |
| `review_waivers[].task_id` | chuỗi hoặc null | Track được miễn review. |
| `review_waivers[].reason` | chuỗi | Lý do miễn review. |
| `review_waivers[].actor` | chuỗi hoặc null | Người miễn review. |
| `review_waivers[].head` | chuỗi | Commit được ghi lại khi miễn review: đầu nhánh track, nếu không có thì HEAD của worktree track; `""` khi không tìm thấy cả hai, hoặc khi lần miễn review được ghi trước khi có trường này. |
| `sessions` | mảng của object | Các session gắn với workflow, cũ nhất trước. |
| `sessions[].session_id` | chuỗi | Id của session. |
| `sessions[].bound_at` | chuỗi | Thời điểm session được gắn lần đầu (UTC). |

## `gin milestone list --json`

| Key | Kiểu | Ý nghĩa |
|---|---|---|
| `schema` | số nguyên | Phiên bản payload, 1. |
| `today` | chuỗi (ngày) | Ngày chạy lệnh, `YYYY-MM-DD`. |
| `unassigned_epics` | số nguyên | Số epic `roadmap` đang mở chưa thuộc milestone nào. |
| `days_per_point` | object | Nhịp dùng để đổi point thành ngày. |
| `days_per_point.value` | số | Số ngày làm việc trên mỗi point. |
| `days_per_point.measured_epics` | số nguyên | Số epic đã đóng mà giá trị được đo từ đó. |
| `days_per_point.assumed` | boolean | True khi chưa đo epic nào và giá trị lấy từ roadmap hoặc mặc định 1. |
| `milestones` | mảng của object | Các milestone đang mở, hoặc tất cả với `--all`, theo ngày bắt đầu. |
| `milestones[].id` | chuỗi | Id bead của milestone. |
| `milestones[].title` | chuỗi | Tiêu đề. |
| `milestones[].status` | chuỗi | `planned`, `scheduled`, `active`, hoặc `closed`. |
| `milestones[].start` | chuỗi (ngày) hoặc null | Ngày đầu của giai đoạn. |
| `milestones[].end` | chuỗi (ngày) hoặc null | Ngày cuối của giai đoạn. |
| `milestones[].kickoff` | chuỗi (ngày) hoặc null | Ngày kick-off; null trước kick-off. |
| `milestones[].lanes` | số nguyên | Số epic chạy song song. |
| `milestones[].finish` | chuỗi (ngày) hoặc null | Ngày epic cuối kết thúc; null khi không tính được lịch. |
| `milestones[].epics` | object | Tiến độ epic. |
| `milestones[].epics.total` | số nguyên | Số epic trong milestone; với milestone đã đóng, gồm cả epic đã chuyển ra sau kick-off. |
| `milestones[].epics.closed` | số nguyên | Số epic đã đóng. |
| `milestones[].epics.moved_out` | số nguyên | Số epic đã chuyển ra khỏi milestone sau kick-off. |
| `milestones[].warnings` | số nguyên hoặc null | Số cảnh báo của các epic; null khi có `error`. |
| `milestones[].error` | chuỗi hoặc null | Lý do lịch lỗi, như vòng phụ thuộc; ngược lại là null. |
| `milestones[].velocity` | object | Các chỉ số velocity của milestone. |
| `milestones[].velocity.committed_points` | số nguyên hoặc null | Số point cam kết lúc kick-off; null trước kick-off. |
| `milestones[].velocity.completed_points` | số nguyên | Tổng point của các epic đã đóng có point. |
| `milestones[].velocity.added_points` | số nguyên | Tổng point của các epic được chuyển vào sau kick-off. |
| `milestones[].velocity.spilled_points` | số nguyên | Tổng point của các epic đã chuyển ra sau kick-off. |
| `milestones[].velocity.spilled_epics` | mảng chuỗi | Id các epic đã chuyển ra sau kick-off. |
| `milestones[].velocity.say_do` | số hoặc null | Điểm hoàn thành chia điểm cam kết, làm tròn 2 chữ số; null khi không có cam kết. |
| `milestones[].velocity.days_per_point` | số hoặc null | Số ngày làm việc đo được trên mỗi point của các epic đã đóng; null khi chưa đo được. |
| `milestones[].velocity.planned_days_per_point` | số hoặc null | Số ngày trên mỗi point ghi lúc kick-off; null khi không có. |
| `milestones[].velocity.accuracy` | số hoặc null | Số ngày trên mỗi point theo kế hoạch chia số đo được; null khi thiếu một trong hai. |
| `forecast` | object hoặc null | Khi nào mọi epic `roadmap` đang mở xong; null khi không có epic nào. |
| `forecast.deadline` | chuỗi (ngày) hoặc null | `Deadline:` của roadmap. |
| `forecast.lanes` | số nguyên | Số lane mặc định. |
| `forecast.start` | chuỗi (ngày) | Ngày bắt đầu tính dự báo. |
| `forecast.finish` | chuỗi (ngày) hoặc null | Ngày epic mở cuối cùng kết thúc; null khi chưa xếp epic nào. |
| `forecast.overflow_days` | số nguyên | Số ngày làm việc quá deadline; 0 khi không có deadline. |
| `forecast.open_epics` | số nguyên | Số epic `roadmap` đang mở. |
| `forecast.unestimated` | số nguyên | Số epic đang mở chưa có ước lượng. |
| `forecast.error` | chuỗi hoặc null | Lý do dự báo dừng sớm, hoặc lý do không đọc được file roadmap (file không đọc được hoặc `Deadline:` sai định dạng); ngược lại là null. |
| `forecast.milestones` | mảng của object | Các milestone đang mở theo thứ tự nối tiếp. |
| `forecast.milestones[].id` | chuỗi | Id bead của milestone. |
| `forecast.milestones[].start` | chuỗi (ngày) hoặc null | Ngày các epic của nó được xếp từ đó; null khi không có epic `roadmap` đang mở. |
| `forecast.milestones[].finish` | chuỗi (ngày) hoặc null | Ngày epic cuối của nó kết thúc; null khi không có epic `roadmap` đang mở. |
| `forecast.milestones[].overflow_days` | số nguyên | Số ngày làm việc quá ngày kết thúc milestone. |
| `forecast.epics` | mảng của object | Một dòng cho mỗi epic `roadmap` đang mở đã được xếp, theo ngày bắt đầu dự kiến. |
| `forecast.epics[].id` | chuỗi | Id bead của epic. |
| `forecast.epics[].title` | chuỗi | Tiêu đề. |
| `forecast.epics[].status` | chuỗi | Trạng thái của bead. |
| `forecast.epics[].milestone` | chuỗi hoặc null | Id milestone; null ngoài milestone đang mở. |
| `forecast.epics[].lane` | số nguyên | Lane, đếm từ 1. |
| `forecast.epics[].planned_start` | chuỗi (ngày) | Ngày làm việc đầu tiên theo kế hoạch. |
| `forecast.epics[].planned_end` | chuỗi (ngày) | Ngày làm việc cuối cùng theo kế hoạch. |
| `forecast.epics[].remaining_days` | số nguyên hoặc null | Số ngày làm việc còn lại; null khi chưa ước lượng. |
| `forecast.epics[].estimate_source` | chuỗi hoặc null | `points`, `days`, hoặc `assumed`; null khi không có ngày nào được xếp. |
| `forecast.epics[].warnings` | mảng của object | Các cảnh báo của epic. |
| `forecast.epics[].warnings[].code` | chuỗi | `overflow`, `late`, `unestimated`, `external_blocker`, `spec_due`, `spec_not_ready`, `after_integration`, `open_bugs`, hoặc `oversized`. |
| `forecast.epics[].warnings[].days` | số nguyên | Số ngày làm việc vượt, chỉ với `overflow` và `oversized`. |
| `forecast.epics[].warnings[].count` | số nguyên | Số bug đang mở, chỉ với `open_bugs`. |

## `gin milestone show --json`

| Key | Kiểu | Ý nghĩa |
|---|---|---|
| `schema` | số nguyên | Phiên bản payload, 1. |
| `id` | chuỗi | Id bead của milestone. |
| `title` | chuỗi | Tiêu đề. |
| `description` | chuỗi | Mô tả; rỗng khi không có. |
| `status` | chuỗi | `planned`, `scheduled`, `active`, hoặc `closed`. |
| `start` | chuỗi (ngày) | Ngày đầu của giai đoạn. |
| `end` | chuỗi (ngày) | Ngày cuối của giai đoạn. |
| `kickoff` | chuỗi (ngày) hoặc null | Ngày kick-off; null trước kick-off. |
| `schedule_start` | chuỗi (ngày) | Ngày bắt đầu xếp lịch: `--start`, nếu không thì kick-off, nếu không nữa thì start. |
| `preview` | boolean | True khi `--start` biến kết quả thành bản xem trước chỉ đọc. |
| `today` | chuỗi (ngày) | Ngày chạy lệnh, `YYYY-MM-DD`. |
| `lanes` | số nguyên | Số epic chạy song song. |
| `away` | object | Ngày nghỉ theo member; rỗng khi không có. |
| `away.*` | mảng của chuỗi | Một mục cho mỗi email member, kèm các ngày hoặc khoảng ngày nghỉ của người đó. |
| `integration` | chuỗi (ngày) hoặc null | Ngày integration; null khi không có. |
| `deadline` | chuỗi (ngày) hoặc null | `Deadline:` của roadmap. |
| `days_per_point` | object | Nhịp dùng để đổi point thành ngày. |
| `days_per_point.value` | số | Số ngày làm việc trên mỗi point. |
| `days_per_point.measured_epics` | số nguyên | Số epic đã đóng mà giá trị được đo từ đó. |
| `days_per_point.assumed` | boolean | True khi chưa đo epic nào và giá trị lấy từ roadmap hoặc mặc định 1. |
| `velocity` | object | Các chỉ số velocity của milestone. |
| `velocity.committed_points` | số nguyên hoặc null | Số point cam kết lúc kick-off; null trước kick-off. |
| `velocity.completed_points` | số nguyên | Tổng point của các epic đã đóng có point. |
| `velocity.added_points` | số nguyên | Tổng point của các epic được chuyển vào sau kick-off. |
| `velocity.spilled_points` | số nguyên | Tổng point của các epic đã chuyển ra sau kick-off. |
| `velocity.spilled_epics` | mảng chuỗi | Id các epic đã chuyển ra sau kick-off. |
| `velocity.say_do` | số hoặc null | Điểm hoàn thành chia điểm cam kết, làm tròn 2 chữ số; null khi không có cam kết. |
| `velocity.days_per_point` | số hoặc null | Số ngày làm việc đo được trên mỗi point của các epic đã đóng; null khi chưa đo được. |
| `velocity.planned_days_per_point` | số hoặc null | Số ngày trên mỗi point ghi lúc kick-off; null khi không có. |
| `velocity.accuracy` | số hoặc null | Số ngày trên mỗi point theo kế hoạch chia số đo được; null khi thiếu một trong hai. |
| `completion_percent` | số nguyên hoặc null | Số epic đã đóng chia tổng số epic của milestone, tính theo phần trăm nguyên; null khi không có epic. |
| `estimate_accuracy` | số hoặc null | Số ngày ước tính chia số ngày làm việc thực tế của các epic đã đóng không có point mà có cả hai, làm tròn 2 chữ số; null khi không có epic như vậy. |
| `capacity_used` | số hoặc null | Tổng ước tính của các epic đã đóng chia `capacity.days`, làm tròn 2 chữ số; null khi không epic đã đóng nào có ước tính hoặc `capacity.days` bằng 0. |
| `capacity` | object | Năng lực làm việc của milestone. |
| `capacity.days` | số nguyên | `lanes` nhân số ngày làm việc, thứ Hai đến thứ Sáu, từ `start` đến `end`, tính cả hai đầu; không trừ ngày `away`. |
| `capacity.estimate_days` | số nguyên | Tổng ước tính của mọi epic của milestone có ước tính; 0 khi không có. |
| `finish` | chuỗi (ngày) hoặc null | Ngày epic cuối kết thúc; null khi chưa xếp epic nào. |
| `overflow_days` | số nguyên | Số ngày làm việc quá `end`. |
| `moved_out` | mảng đối tượng | Các epic đã chuyển ra sau kick-off, theo id. |
| `moved_out[].id` | chuỗi | Id bead của epic. |
| `moved_out[].title` | chuỗi | Tiêu đề. |
| `moved_out[].status` | chuỗi | Trạng thái bead. |
| `moved_out[].points` | số nguyên hoặc null | Story point; null khi không có. |
| `moved_out[].moved_out_to` | chuỗi hoặc null | Milestone nhận epic; null khi chuyển ra ngoài mọi milestone. |
| `epics` | mảng của object | Các epic của milestone, theo ngày bắt đầu dự kiến. |
| `epics[].id` | chuỗi | Id bead của epic. |
| `epics[].title` | chuỗi | Tiêu đề. |
| `epics[].status` | chuỗi | Trạng thái của bead. |
| `epics[].estimate_days` | số nguyên hoặc null | Ước lượng theo ngày làm việc; null khi không có. |
| `epics[].points` | số nguyên hoặc null | Story point; null khi không có. |
| `epics[].points_reason` | chuỗi hoặc null | Lý do đặt point; null khi không có point. |
| `epics[].estimate_source` | chuỗi hoặc null | `points`, `days`, hoặc `assumed`; null khi không có ngày nào được xếp. |
| `epics[].actual_days` | số nguyên hoặc null | Số ngày làm việc từ lúc bắt đầu đến lúc đóng, tính đến hôm nay với epic đã bắt đầu còn mở; null khi chưa bắt đầu, hoặc đã đóng mà không có ngày đóng. |
| `epics[].actual_days_per_point` | số hoặc null | Số ngày thực tế chia point; null khi thiếu một trong hai. |
| `epics[].remaining_days` | số nguyên hoặc null | Số ngày làm việc còn lại; null khi chưa ước lượng. |
| `epics[].assumed_days` | số nguyên hoặc null | Số ngày được xếp cho epic chưa có ước lượng; null khi đã ước lượng. |
| `epics[].spec_confirmed` | boolean hoặc null | Spec của epic đã xác nhận hay chưa; null khi không đọc được event log. |
| `epics[].planned_start` | chuỗi (ngày) | Ngày làm việc đầu tiên theo kế hoạch. |
| `epics[].planned_end` | chuỗi (ngày) | Ngày làm việc cuối cùng theo kế hoạch. |
| `epics[].depends_on` | mảng của chuỗi | Các epic trong milestone này chặn nó. |
| `epics[].external_depends_on` | mảng của object | Các blocker ngoài milestone này. |
| `epics[].external_depends_on[].id` | chuỗi | Id của epic chặn. |
| `epics[].external_depends_on[].milestone` | chuỗi hoặc null | Milestone của nó; null khi không có. |
| `epics[].warnings` | mảng của object | Các cảnh báo của epic. |
| `epics[].warnings[].code` | chuỗi | `overflow`, `late`, `unestimated`, `external_blocker`, `spec_due`, `spec_not_ready`, `after_integration`, `open_bugs`, hoặc `oversized`. |
| `epics[].warnings[].days` | số nguyên | Số ngày làm việc vượt, chỉ với `overflow` và `oversized`. |
| `epics[].warnings[].count` | số nguyên | Số bug đang mở, chỉ với `open_bugs`. |

## `gin team check --format json`

| Key | Kiểu | Ý nghĩa |
|---|---|---|
| `status` | chuỗi | `ok` hoặc `rejected`. |
| `gate` | chuỗi | Gate đã được kiểm tra. |
| `url` | chuỗi | URL của pull request. |
| `reasons` | mảng của chuỗi | Vì sao pull request không đạt gate; rỗng khi `ok`. |
| `approvers` | mảng của object | Các approver được tính cho gate này. |
| `approvers[].login` | chuỗi | Login trên host. |
| `approvers[].email` | chuỗi | Email của member. |
| `approvers[].roles` | mảng của chuỗi | Các role của member. |
| `artifact` | chuỗi | Đường dẫn spec hoặc plan được duyệt; rỗng với `ship`. |
| `notes` | mảng của chuỗi | Ghi chú không làm gate thất bại. |
| `kind` | chuỗi hoặc null | Loại epic (`capability`, `technical`, hoặc `parity`) với `requirement_confirmed`; ngược lại là null. |

## `gin team pending --format json`

| Key | Kiểu | Ý nghĩa |
|---|---|---|
| `pending` | mảng của object | Một dòng cho mỗi pull request đang mở của một branch ứng viên. |
| `pending[].gate` | chuỗi hoặc null | Gate mà pull request phục vụ; null ở dòng track. |
| `pending[].branch` | chuỗi | Tên branch. |
| `pending[].url` | chuỗi | URL của pull request; rỗng khi tra cứu lỗi. |
| `pending[].author` | chuỗi | Login của tác giả; rỗng khi tra cứu lỗi. |
| `pending[].epic` | chuỗi hoặc null | Id epic, khi biết. |
| `pending[].approvals` | mảng của chuỗi | Các login đã approve. |
| `pending[].missing` | mảng của chuỗi | Các lý do gate đưa ra trước khi merge; rỗng ở dòng track. |
| `pending[].missing_roles` | mảng của object | Một mục cho mỗi approval còn thiếu. |
| `pending[].missing_roles[].roles` | mảng của chuỗi | Các role mà người giữ bất kỳ role nào cũng có thể approve. |
| `pending[].missing_roles[].area` | chuỗi hoặc null | Area, với policy `area_lead`; ngược lại là null. |
| `pending[].notes` | mảng của chuỗi | Ghi chú, như `approvals: host`. |
| `pending[].error` | chuỗi | Lý do tra cứu lỗi; chỉ có ở dòng bị lỗi. |

## `gin team whoami --format json`

| Key | Kiểu | Ý nghĩa |
|---|---|---|
| `email` | chuỗi | Email member của bạn. |
| `login` | chuỗi | Login của bạn trên host. |
| `roles` | mảng của chuỗi | Các role của bạn. |
| `areas` | mảng của chuỗi | Các area bạn làm việc. |
| `technical` | boolean | True khi bạn là lead của một area hoặc giữ một role trong `roles` của area. |
| `agent` | boolean | True khi member là agent (`agent: true`). |

## `gin team ready --format json`

| Key | Kiểu | Ý nghĩa |
|---|---|---|
| `ready` | mảng của object | Các bead sẵn sàng trong area của bạn, rồi các bead có claim đã hết hạn. |
| `ready[].id` | chuỗi | Id của bead. |
| `ready[].title` | chuỗi | Tiêu đề. |
| `ready[].assignee` | chuỗi | Email người được giao; rỗng khi chưa ai claim. |
| `ready[].areas` | mảng của chuỗi | Các label `area:`. |
| `ready[].priority` | số nguyên hoặc null | Độ ưu tiên của bead. |
| `ready[].lane` | chuỗi hoặc null | `Lane:` của bead track. |
| `ready[].branch` | chuỗi hoặc null | Branch của lane với bead track. |
| `ready[].released` | boolean | True với bead có label `released`; không có ở claim đã hết hạn. |
| `ready[].expired_claim` | chuỗi | Email người giữ claim đã hết hạn; chỉ có ở dòng như vậy. |
