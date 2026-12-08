# 测试说明

[English](TESTING.md) · 返回 [README](../README-CN.md) · [English](../readme.md)

本页记录 `tests/test_offline.py` 离线测试的检查内容、运行命令、每个测试类的断言，以及需要实际 Azure 订阅或 GPU 才能验证的部分。

## 检查项

| 检查项 | 命令 | 依赖条件 | 能证明什么 | 不能证明什么 |
|---|---|---|---|---|
| 离线单元测试 | `python -m unittest discover -s tests -v` | 仅需 Python 3.9+ 标准库 | 全部 6 个脚本的 Python 语法；`UserManager` 的认证、校验、持久化与损坏回退；`app_clean.py` 的静态契约；Bicep、`azure.yaml`、`requirements.txt`、示例图像与双语 `docs/` 回链；`BiomedParse-Fine-Tuning/` 的目录结构、提示词提取与 Dice 均值复算；根目录 README 证据数字一致性 | Azure AI Foundry 端点是否在线响应、`azd up` 在真实订阅中是否成功，或 GPU 微调在新数据集上是否收敛 |
| 本地 UI 冒烟启动 | `streamlit run app_clean.py` | `requirements.txt` 中的依赖包与已部署的 2D/3D 端点 | Streamlit 界面可在端口 `8501` 启动并接受登录和侧边栏配置 | 未部署 Azure AI Foundry 模型时的医学影像分割精度 |
| 端点连通性探测 | `curl -X POST <endpoint-url> -H "Authorization: Bearer <api-key>" -H "Content-Type: application/json" -d '{"test": "connection"}'` | 已部署的 MedImageParse 2D 或 3D 端点 | 网络可达且 API Key 被端点接受 | 医学影像分割掩码的质量 |

## 离线测试

```powershell
python -m unittest discover -s tests -v
```

这 24 项测试不发起任何网络请求，不导入 `streamlit`、`torch`、`numpy`、`Pillow`、`matplotlib` 或 `nibabel`，并将 `user_auth.USERS_FILE` 隔离在临时目录中，不改动当前用户主目录。

| 测试类 | 测试数 | 断言内容 |
|---|---|---|
| `TestPythonSyntax` | 2 | 全部 6 个 Python 文件（`app_clean.py`、`user_auth.py` 与 `BiomedParse-Fine-Tuning/` 下 4 个脚本）均通过 `ast.parse` 语法解析；`UserManager` 定义了全部 13 个预期方法 |
| `TestUserManager` | 7 | 默认 `admin` 账户以 `admin123` 的 SHA-256 哈希和 `MedImageParse (2D)` 默认配置初始化；`authenticate` 通过正确凭据并拒绝错误或不存在用户；`add_user` 校验用户名 >= 3 位、密码 >= 6 位、去重与落盘；`change_password` 校验原密码、长度下限并持久更新；`delete_user` 禁止删除 `admin` 并正常删除普通用户；`save_user_config` / `get_user_config` 完整读写；损坏的 JSON 文件自动回退重建默认 `admin` |
| `TestAppCleanStaticContracts` | 4 | `app_clean.py` 定义全部 7 个辅助函数（`show_login_page`、`check_authentication`、`show_account_settings`、`load_user_config`、`save_user_config`、`decode_base64_to_nifti`、`plot_3d_slices`）、两种模型模式与 4 个 `AI_FOUNDRY_MedImageParse*` 环境变量、关键协议常量（`1024x1024`、`timeout=300`、`348` 字节 NIfTI 校验、`16` 个生物医学类别、`input_data` 载荷结构）以及 `admin123` 默认登录提示 |
| `TestInfraAndAssets` | 4 | `azure.yaml` 指向 `appservice` 与 `python`；`requirements.txt` 固定 5 个预期依赖包；`infra/main.bicep`、`infra/main.parameters.json`、`infra/modules/app-service.bicep`（`B1`、`PYTHON|3.11`、`httpsOnly: true`、`minTlsVersion: '1.2'`、端口 `8000`、`/healthz`）和 `infra/modules/monitor.bicep`（`30` 天日志保留、`1` GB 日上限）齐备且一致；`test_images/heart.png` 为合法 PNG，`test_images/chris_t1.nii.gz` 为有效 gzip，或指向 `4,183,263` 字节原文件的 Git LFS 指针；每个 `docs/*.md` 均有 `_CN.md` 对等页并链接回根目录 README |
| `TestBiomedParseChapter` | 4 | `BiomedParse-Fine-Tuning/` 保留 4 个脚本、`requirements.txt`、中英文 README 与合法 PNG 对比图；通过 AST 从 `visualize_2d.py` 提取的 `get_organ_prompt` 将 `slice025_left_kidney.png` 映射为 `"left kidney"`、`slice030_liver.png` 映射为 `"liver"`；`finetune_2d.py` 与 `finetune_3d.py` 保持 `NUM_EPOCHS = 100`、`LEARNING_RATE = 1e-5` 及 `TARGET_ORGANS` 键 `{11, 12}`；6 张 2D 测试切片的算术均值（`42.5%` -> `91.0%`，`+48.5%`）与 2 个 3D 肾上腺均值（`73.9%` -> `90.2%`，`+16.3%`）与 `BiomedParse-Fine-Tuning/README.md` 一致 |
| `TestEvidenceParity` | 3 | 根目录保留精确文件名（`readme.md` 与 `README-CN.md`）；核心指标（`1024`、`16`、`300`、`348`、`3.11`、`8000`、`30`、`371M`、`42.5%`、`91.0%`、`+48.5%`、`73.9%`、`90.2%`、`+16.3%`）在根目录 README 与源文件间一致；新版根目录 README 的实现效果章节不再沿用旧稿中未经章节数据证实的 `+81%` 声称 |

## 未在离线测试中验证的范围

- **Azure 资源编排与在线模型端点。** `azd up`、Azure AI Foundry Hub/项目创建、RBAC 生效以及对 `medimageparse-2d` 和 `medimageparse-3d` 的实时 HTTP 推理依赖付费 Azure 订阅，不包含在 `tests/test_offline.py` 内。
- **Streamlit 运行时页面渲染。** `app_clean.py` 在模块顶层执行 `st.set_page_config` 和 `st.stop()`，因此离线测试采用 `ast` 静态检查而非直接导入执行。
- **GPU 微调与可视化脚本。** `BiomedParse-Fine-Tuning/finetune_2d.py`、`finetune_3d.py`、`visualize_2d.py` 和 `visualize_3d.py` 依赖 CUDA、`microsoft/BiomedParse`、`4.4` GB 的 `biomedparse_v2.ckpt` 权重与 CT-AMOS 数据集。
- **未改动原始文件中的已知静态边界。** `infra/modules/app-service.bicep` 配置了 `ADMIN_PASSWORD`，但 `user_auth.py` 并未读取该变量（默认以 `admin123` 初始化 `admin`）；`.github/workflows/azure-deploy.yml` 引用了 `src/requirements.txt` 而非根目录的 `requirements.txt`；`BiomedParse-Fine-Tuning/finetune_3d.py` 末尾汇总打印含未加引号的 f-string 表达式（`{Organ:<25}`、`{Average:<25}`），可通过 `ast.parse` 但运行到末尾会抛出 `NameError`；`BiomedParse-Fine-Tuning/finetune_3d.py` 将 ID `11` 映射为右肾上腺、`12` 映射为左肾上腺，而 `visualize_3d.py` 将 `11` 映射为左肾上腺、`12` 映射为右肾上腺。
