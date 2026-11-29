# test-environment

Cách dựng bản FlashTicket **thử nghiệm** trên máy `exp-app` (Docker Compose, mỗi service một project).
Code FlashTicket nằm ở repo của nhóm; thư mục này chỉ chứa phần lab thêm vào.

| Thư mục | Nội dung |
|---|---|
| `overrides/` | File phủ của lab lên `deploy/app/<service>.yml` của nhóm: gắn hook tiêm lỗi, bật Java agent, giới hạn bộ nhớ, nhãn log |
| `infra/` | Phần bổ sung cho hạ tầng của nhóm: bật log PostgreSQL có ích cho RCA |
| `scripts/` | `build.sh` (build image ARM từ một commit), `hieu_luc.py` (dựng cấu hình hiệu lực = file nhóm + file phủ, so với bản đang chạy), `deploy.sh` (triển khai, hoàn tác) |

Trên máy: `/opt/flashticket/{src,build,compose,env,infra,secrets,otel}`.

Chủ sở hữu trên exp-app (kiểm 29/11/2026). Việc build, dựng cấu hình, triển khai chạy bằng `ubuntu`, không dùng `sudo`; thư mục nào `ubuntu` ghi vào thì thuộc `ubuntu`. Tạo thư mục mới bằng `sudo install -d -o ubuntu -g ubuntu -m <quyền>`, không `sudo mkdir`.

| Thư mục | Chủ | Quyền | Ai ghi |
|---|---|---|---|
| `/opt/flashticket` | root | 755 | không ai (chỉ chứa thư mục con) |
| `build/` | ubuntu | 755 | `build.sh` (worktree `<sha8>/`, log), `hieu_luc.py`, `deploy.sh` (tiến độ), sao lưu DB |
| `src/` | ubuntu | 755 | `build.sh` (`git fetch`, `worktree add`) |
| `compose/` | ubuntu | 755 | cấu hình hiệu lực đang chạy |
| `env/`, các thư mục env mới | ubuntu | 700 (file 600) | người dựng env; có bí mật, không in |
| `infra/`, `secrets/`, `otel/` | ubuntu | 755 | lúc dựng máy |
| `docs/` | root | 755 | không ai | Tên project Compose giữ dạng `flash-ticket-<service>`, `flash-ticket-infra`, `flash-ticket-keycloak` vì volume DB gắn theo tên project.
Image đang chạy: `ft-local/<service>:arm64-t067-36a3725d` (build trên exp-app từ commit `36a3725d`).
