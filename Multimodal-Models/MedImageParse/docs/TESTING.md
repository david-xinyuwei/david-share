# Testing

[中文](TESTING_CN.md) · back to the [README](../readme.md) · [中文 README](../README-CN.md)

This page records what the offline tests in `tests/test_offline.py` check, how to run them, what each test class asserts, and what requires a live Azure subscription or GPU.

## The checks

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Offline unit tests | `python -m unittest discover -s tests -v` | Python 3.9+ standard library only | Python syntax of all 6 scripts; `UserManager` authentication, validation, persistence, and corruption fallback; static contracts of `app_clean.py`; Bicep, `azure.yaml`, `requirements.txt`, sample assets, and bilingual `docs/` backlinks; `BiomedParse-Fine-Tuning/` structure, prompt extraction, and reported Dice averages; README evidence-number parity | that Azure AI Foundry endpoints respond, that `azd up` succeeds in a live subscription, or that GPU fine-tuning converges on a new dataset |
| Local UI smoke run | `streamlit run app_clean.py` | packages in `requirements.txt` and live 2D/3D endpoints | that the Streamlit interface starts on port `8501` and accepts login and sidebar configuration | endpoint segmentation accuracy without deployed Azure AI Foundry models |
| Endpoint health probe | `curl -X POST <endpoint-url> -H "Authorization: Bearer <api-key>" -H "Content-Type: application/json" -d '{"test": "connection"}'` | deployed MedImageParse 2D or 3D endpoint | network reachability and API key acceptance | segmentation mask quality on medical images |

## Offline tests

```powershell
python -m unittest discover -s tests -v
```

The 24 tests make no network call, do not import `streamlit`, `torch`, `numpy`, `Pillow`, `matplotlib`, or `nibabel`, and isolate `user_auth.USERS_FILE` inside a temporary directory so the caller's home directory is untouched.

| Test class | Tests | What it asserts |
|---|---|---|
| `TestPythonSyntax` | 2 | all 6 Python files (`app_clean.py`, `user_auth.py`, and the 4 scripts in `BiomedParse-Fine-Tuning/`) parse cleanly with `ast.parse`; `UserManager` defines all 13 expected methods |
| `TestUserManager` | 7 | default `admin` account is initialized with SHA-256 hash of `admin123` and `MedImageParse (2D)` config; `authenticate` accepts valid credentials and rejects wrong or missing users; `add_user` enforces username >= 3 chars, password >= 6 chars, uniqueness, and persistence; `change_password` checks old password, minimum length, and persists updates; `delete_user` blocks removing `admin` and deletes regular users; `save_user_config` / `get_user_config` round-trip cleanly; a corrupted JSON file falls back to the default `admin` user |
| `TestAppCleanStaticContracts` | 4 | `app_clean.py` defines all 7 helper functions (`show_login_page`, `check_authentication`, `show_account_settings`, `load_user_config`, `save_user_config`, `decode_base64_to_nifti`, `plot_3d_slices`), both model modes and 4 `AI_FOUNDRY_MedImageParse*` environment variables, key protocol constants (`1024x1024`, `timeout=300`, `348`-byte NIfTI check, `16` biomedical categories, `input_data` schema), and the `admin123` login hint |
| `TestInfraAndAssets` | 4 | `azure.yaml` targets `appservice` and `python`; `requirements.txt` pins the 5 expected packages; `infra/main.bicep`, `infra/main.parameters.json`, `infra/modules/app-service.bicep` (`B1`, `PYTHON|3.11`, `httpsOnly: true`, `minTlsVersion: '1.2'`, port `8000`, `/healthz`), and `infra/modules/monitor.bicep` (`30`-day retention, `1` GB daily cap) are present and consistent; `test_images/heart.png` is a valid PNG and `test_images/chris_t1.nii.gz` is either gzip or the Git LFS pointer of the `4,183,263`-byte file; every `docs/*.md` file has a `_CN.md` twin and links back to the root README |
| `TestBiomedParseChapter` | 4 | `BiomedParse-Fine-Tuning/` keeps its 4 scripts, `requirements.txt`, bilingual READMEs, and valid PNG comparison charts; `get_organ_prompt` extracted via AST from `visualize_2d.py` maps `slice025_left_kidney.png` to `"left kidney"` and `slice030_liver.png` to `"liver"`; `finetune_2d.py` and `finetune_3d.py` keep `NUM_EPOCHS = 100`, `LEARNING_RATE = 1e-5`, and `TARGET_ORGANS` IDs `{11, 12}`; arithmetic averages of the 6 reported 2D slices (`42.5%` -> `91.0%`, `+48.5%`) and 2 reported 3D adrenal glands (`73.9%` -> `90.2%`, `+16.3%`) match `BiomedParse-Fine-Tuning/README.md` |
| `TestEvidenceParity` | 3 | root filenames stay exact (`readme.md` and `README-CN.md`); core metrics (`1024`, `16`, `300`, `348`, `3.11`, `8000`, `30`, `371M`, `42.5%`, `91.0%`, `+48.5%`, `73.9%`, `90.2%`, `+16.3%`) match across root READMEs and source files; the unverified `+81%` claim from the legacy README is excluded from the Results section of the root README pair |

## What is not tested offline

- **Azure resource provisioning and model endpoints.** `azd up`, Azure AI Foundry Hub/Project creation, RBAC propagation, and live HTTP inference against `medimageparse-2d` and `medimageparse-3d` require a paid Azure subscription and are not executed by `tests/test_offline.py`.
- **Streamlit runtime rendering.** `app_clean.py` calls `st.set_page_config` and `st.stop()` at module import time; offline tests therefore inspect it via `ast` rather than importing it.
- **GPU fine-tuning and visualization scripts.** `BiomedParse-Fine-Tuning/finetune_2d.py`, `finetune_3d.py`, `visualize_2d.py`, and `visualize_3d.py` require CUDA, `microsoft/BiomedParse`, the `4.4` GB `biomedparse_v2.ckpt` checkpoint, and CT-AMOS datasets.
- **Known static caveats in unchanged original files.** `infra/modules/app-service.bicep` sets `ADMIN_PASSWORD`, which `user_auth.py` does not read (it initializes `admin` with `admin123`); `.github/workflows/azure-deploy.yml` references `src/requirements.txt` instead of root `requirements.txt`; `BiomedParse-Fine-Tuning/finetune_3d.py` has unquoted f-string names (`{Organ:<25}`, `{Average:<25}`) in its final summary print, which pass `ast.parse` but would raise `NameError` at runtime; and `BiomedParse-Fine-Tuning/finetune_3d.py` maps organ ID `11` to right adrenal and `12` to left adrenal whereas `visualize_3d.py` maps `11` to left and `12` to right.
