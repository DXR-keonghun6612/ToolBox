# python_toolbox

범용 Python 유틸리티 - dataclass 직렬화, 설정, 파일 입출력, 등록 검증, 작업 띄우기와 실행, 기록

## 구조

계층 다섯 - `constant` <- `schema`, `file`, `registry`, `system`, `clock`, `output/text` <- `config` <- `output/log` <- `run/`. 같은 계층은 서로 모름.
화살표는 직접 import - 다른 화살표로 닿는 참조는 뺌.

```mermaid
graph RL
    subgraph python_toolbox
        constant["<b>constant.py</b><br/>Code"]
        schema["<b>schema.py</b><br/>Data_Schema"]
        registry["<b>registry.py</b><br/>Registry"]
        system["<b>system.py</b><br/>PYTHON_VERSION, Operating_System, File_Lock"]
        clock["<b>clock.py</b><br/>Time_Utils"]
        config["<b>config.py</b><br/>Config, CONFIGS, Config_Space"]
    end
    subgraph output [output/]
        text["<b>text.py</b><br/>Str_adjust, Progress_bar"]
        log["<b>log.py</b><br/>Log_Config, Attach"]
    end
    subgraph file_pkg [file/]
        file["<b>__init__.py</b><br/>Read_from, Write_to, File_Result"]
    end
    subgraph run [run/]
        process["<b>process.py</b><br/>Follow_parent"]
        unit["<b>unit.py</b><br/>Unit_Config"]
        job["<b>job.py</b><br/>Job, Job_Config, JOBS, Run_Code"]
        key_job["<b>key_job.py</b><br/>Key_Job, Done"]
        launcher["<b>launcher.py</b><br/>Launcher, Launcher_Config"]
    end
    file -->|Code 이어 붙임| constant
    config -->|상속| schema
    config --> registry
    config --> file
    log -->|상속| config
    unit -->|log 칸| log
    job -->|상속| unit
    key_job -->|상속| job
    key_job --> process
    launcher -->|JOBS 로 띄움| job
    launcher --> process
```

- 설정 셋 - launcher 설정, 작업 구성 설정(`Job_Config` 하위), 기능 설정(작업 구성 설정의 `meta` 아래). meta 공간은 `Config_Space` 하나
- 작업 이름 하나가 meta 의 맨 위 key 이자 `JOBS` 의 등록 이름 - 작업 구성 설정에 `object_type` 없음
- 이름 - `config` 는 설정 객체(`Config` 하위)에만, 설정 dict 와 그 파일 경로, 폴더는 `meta`(`meta`, `meta_path`, `meta_folder`)
- `output/` 은 밖으로 내보내는 것 - 기록 선언(`log`), 터미널 글(`text`)
- `__init__.py` 는 다시 내보낼 것이 있는 `file/` 에만 - 나머지는 namespace package, 모듈까지 적어 import

## 기반

| 무엇 | 종류 | 쓰는 곳 |
| --- | --- | --- |
| `Data_Schema` | 부모 - 칸 타입, dict <-> 객체(`Serialize`, `From_dict`, `Replace`), 검사(`Check`), 정체성(`Identity`, `Hash`, `Field_hashes`, `Diff`). 뺄 칸은 `__exclude_identity__` | 저장할 데이터, 설정 |
| `Data_Schema` 하위 값 타입 | JSON 밖 값(배열 등)을 감쌈 - override `Digest`, `Save`, `Load`, `SUFFIX` | 사용처의 큰 값 |
| `Config` | 부모 - 설정. 하위 클래스는 `CONFIGS.Register_module(key)` 로 등록 | 설정 |
| `Unit_Config` | 부모 - 기록 선언(`log`) | 기능 설정 노드 |
| `Job_Config` | 부모 - 작업 구성 설정. 상속해 그 작업의 칸을 더하고 `CONFIGS.Register_module(config_type)` 으로 등록 | 사용처 작업의 설정 |
| `Job` | 부모 - `Work(**기능 설정)` 구현, override `Outcome`, `Locate_workspace`, `Locate_save_root`, `LOG_DIR`, `CACHE_DIR`. `JOBS.Register_module(작업 이름)` 으로 등록 - launcher 를 짓기 전에 import | 사용처 job |
| `Key_Job` | 부모 - `Work(키, **기능 설정)` 구현, 필요하면 `Keys`, `Prepare`, `Finish`, `Init_worker`. `Run(keys, workers)` | 키마다 같은 일을 하는 job |
| `Follow_parent` | 함수 - 자식 프로세스가 시작할 때 부름 | 사용처가 직접 띄우는 `multiprocessing` 자식 |
| `Launcher_Config` | 부모 - 자기 칸을 더함 | 사용처 진입점의 설정 |
| `Launcher` | 부모 - `config` 타입. `Run(names, job_args, job_bases)` - 바탕은 `Job_Base` | 사용처 진입점 |
| `File_Process` | 부모 - 처리기. `_Read`, `_Write`, 반응 표 `READ_ERRORS`, `WRITE_ERRORS`. `FILE_PROCESS` 에 등록 | 새 파일 포맷 |

## Workflow

| 대상 | 목적 | 추가 의존 |
| --- | --- | --- |
| `pip install -e .` | 패키지 설치 | `pyyaml`, `tqdm` |
| `pytest` | `tests/` 흐름 테스트. job 클래스, 프로세스 대상은 `tests/support/` - spawn 자식이 다시 import | `dev` extra |
