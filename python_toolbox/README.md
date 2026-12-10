# python_toolbox

범용 Python 유틸리티 - dataclass 직렬화, 설정, 파일 입출력, 등록 검증, 작업 띄우기와 실행, 기록

## 구조

계층 다섯 - `constant` <- `schema`, `file`, `registry` <- `config` <- `log` <- `run/`. 같은 계층은 서로 모름. `run/` 안은 process <- unit <- job <- key_job, launcher.

```mermaid
graph RL
    subgraph python_toolbox
        constant["<b>constant.py</b><br/>Code"]
        schema["<b>schema.py</b><br/>Data_Schema"]
        registry["<b>registry.py</b><br/>Registry"]
        config["<b>config.py</b><br/>Base_Config, CONFIGS, Config_Space"]
        log["<b>log.py</b><br/>Log_Config, Attach"]
    end
    subgraph file_pkg [file/]
        file["<b>__init__.py</b><br/>Read_from, Write_to, File_Result"]
    end
    subgraph run
        unit["<b>unit.py</b><br/>Unit_Config, Diff"]
        process["<b>process.py</b><br/>Follow_parent"]
        job["<b>job.py</b><br/>Job + Config, JOBS, Run_Code"]
        key_job["<b>key_job.py</b><br/>Key_Job, Done"]
        launcher["<b>launcher.py</b><br/>Launcher + Config"]
    end
    file -->|결과 코드| constant
    config -->|Data_Schema 상속| schema
    config -->|CONFIGS| registry
    config -->|설정 파일| file
    log -->|Config 구조 상속| config
    unit -->|Config 구조 상속| config
    unit -->|log| log
    job -->|Config 구조 상속| unit
    job -->|자기 기록 선언| log
    job -->|JOBS| registry
    job -->|결과 코드| constant
    launcher -->|Config 구조 상속| unit
    launcher -->|space - meta| config
    launcher -->|JOBS| job
    launcher -->|launcher 설정 - 파일, dict| config
    launcher -->|프로세스로 띄움| job
    launcher -->|자기 기록 선언| log
    launcher -->|job 프로세스 - 부모 따라 끝남| process
    key_job -->|Job 상속| job
    key_job -->|워커 - 부모 따라 끝남| process
    key_job -->|워커 기록 선언| log
```

- 설정의 목표 - 파일, argv 로 meta 를 만들고 참조로 다른 값을 가져와, 필요한 설정 하나를 지음. hydra 와 비슷한 기능
- 설정 셋 - launcher 설정, 작업 구성 설정(`Job_Config` 하위), 기능 설정(작업 구성 설정의 `meta` 아래). meta 공간은 `Config_Space` 하나 - `${...}` 는 공간 전체에서 풂
- 작업 구성 설정 클래스는 사용처가 `Job_Config` 를 상속해 그 작업의 칸(기본값, 검사)을 더함 - 설정 파일의 `config_type` 이 `CONFIGS` 에서 고름. 같은 job 에 구성이 다른 설정을 바꿔 끼움
- 작업 구성 설정에 `object_type` 없음 - meta 의 작업 이름이 곧 `JOBS` 의 등록 이름
- Launcher 는 준비와 띄우기까지 - `Run` 때 작업 구성 설정, 기능 설정을 짓고 `JOBS` 에서 작업 이름으로 job 클래스를 꺼내 띄움. 그 뒤(일, 실패 판단)는 job
- job 은 `(이름, 바탕 경로, **작업 구성 칸)` 으로 지어지고 `Run(**기능 설정)` - 결과는 `(코드, 내용)`. 기능 설정 남기기와 비교는 사용처 `Work`
- 사용처가 구현하는 것은 `Work` 하나 - 실행 방식(키 반복, 워커 풀)은 toolbox 하위 클래스의 `Run`, `Run` 이 돌리는 일은 초기화에서 정함
- 실행 인자(돌릴 키, 워커 수)는 설정 밖 - `Run` 의 이름 있는 인자. 결과 정체성, 기능 설정에 안 섞임. launcher 는 `Run` 시그니처로 이름만 봄
- 결과 코드는 `IntEnum` - 공용 `Code`(`constant`) 뒤에 계층(`File_Code`, `Run_Code`), 실행 방식, 사용처의 enum 을 이어 붙임(첫 값 `max(앞) + 1`).
  번호는 선언 차례, 갈래가 다른 enum 끼리는 겹침 - 읽는 쪽은 0 인지와 이름
- 파일 입출력의 결과는 `File_Result(code, data, reason)` - 반응 표의 예외만 코드로, 나머지는 던짐. 실패는 `python_toolbox.file` logger
- 쓰기는 `<파일 이름>.tmp` 에 쓴 뒤 이름을 바꿈 - 실패하면 tmp 를 지우고 원래 파일은 그대로
- 자식 프로세스는 부모가 사라지면 따라 끝남 - 자식이 부모를 감시(`Follow_parent`), 사슬로 아래까지. 죽은 부모는 자식을 못 끊음
- 기능 설정 묶음의 값은 설정(`config_type` 이 있는 dict)이든 단순한 값이든 됨
- 경로 바탕은 launcher 가 쥠 - `workspace`, `save_path`(`workspace` 기준). meta 의 작업에는 경로 칸 없음
- job 에 주는 바탕 둘 - 바탕 경로(작업마다 `workspace` / `<workspace>/<save_path>`, `Run` 의 `job_bases`), 저장 바탕 `<workspace>/<save_path>`
- job 자리, 저장 위치는 job 생성자가 정함 - 기본 `<바탕 경로>/<이름>`(`Locate_workspace`), `<저장 바탕>/<이름>`(`Locate_save_root`). 다른 자리가 필요한 job 이 override. 저장 위치 아래는 `Work`
- job 자리 아래 기록 `.log/`, cache `.cache/` - 그 job 만 씀. 폴더 이름은 job 클래스 상수(`LOG_DIR`, `CACHE_DIR`), override
- 바탕 경로는 없으면 생성자가 실패, job 자리와 저장 위치는 없으면 job `Run` 이 만들고 WARNING
- 기록은 가진 쪽이 듦 - job 기록은 job 의 선언(`config.log`, job 자리 아래), launcher 기록은 띄움과 결과만(launcher `workspace` 아래)
- job 모듈 import 는 사용처 - 등록(`JOBS`, `CONFIGS`)되려면 launcher 를 짓기 전에
- 폴더는 묶는 기준이 있을 때만 - `run/` 은 한 번의 실행, `file/` 은 디스패치 하나 뒤의 포맷 처리기. 기록 선언(`log`)은 실행 밖에서도 씀
- `__init__.py` 는 다시 내보낼 것이 있는 `file/` 에만 - 나머지는 namespace package, 모듈까지 적어 import

결정

- `Registry` 와 `Config_Space` 를 합치지 않음 - 담는 것(코드 / 데이터), 채워지는 때(import / 실행), 같은 key(실패 / 덮어씀)가 반대
- 파일 입출력 실패는 예외 대신 결과 코드 - 죽을지는 소비처가 정함. 코드 0 이 성공이라 결과는 tuple 이 아닌 `File_Result` - 옛 `ok, data =` 가 바로 깨짐
- 이름 - `config` 가 붙은 이름은 설정 객체(`Base_Config` 하위)에만, 설정 dict 와 그 파일의 경로, 그 폴더는 `meta` 가 붙은 이름(`meta`, `meta_path`, `meta_folder`)

## 기반

| 무엇 | 종류 | 쓰는 곳 |
| --- | --- | --- |
| `Data_Schema` | 부모 - 직렬화 | 저장할 데이터 |
| `Base_Config` | 부모 - 설정. 하위 클래스는 `CONFIGS.Register_module(key)` 로 등록 | 설정 |
| `Unit_Config` | 부모 - 기록 선언, 정체성(`Hash`, `Diff`). 뺄 칸은 `__exclude_identity__` 에 더함 | 기능 설정 노드 |
| `Job_Config` | 부모 - 작업 구성 설정. 상속해 그 작업의 칸을 더하고 `CONFIGS.Register_module(config_type)` 으로 등록 | 사용처 작업의 설정 |
| `Job` | 부모 - `Work(**기능 설정)` 구현, override `Outcome`, `Locate_workspace`, `Locate_save_root`, `LOG_DIR`, `CACHE_DIR`. `JOBS.Register_module(작업 이름)` 으로 등록 | 사용처 job |
| `Key_Job` | 부모 - `Work(키, **기능 설정)` 구현, 필요하면 `Keys`, `Prepare`, `Finish`, `Init_worker`. `Run(keys, workers)` | 키마다 같은 일을 하는 job |
| `Follow_parent` | 함수 - 자식 프로세스가 시작할 때 부름 | 사용처가 직접 띄우는 `multiprocessing` 자식 |
| `Launcher_Config` | 부모 - 자기 칸을 더함 | 사용처 진입점의 설정 |
| `Launcher` | 부모 - `config` 타입. `Run(names, job_args, job_bases)` - 바탕은 `Job_Base` | 사용처 진입점 |
| `File_Process` | 부모 - 처리기. `_Read`, `_Write`, 반응 표 `READ_ERRORS`, `WRITE_ERRORS`. `FILE_PROCESS` 에 등록 | 새 파일 포맷 |

## Workflow

| 대상 | 목적 | 추가 의존 |
| --- | --- | --- |
| `pip install -e .` | 패키지 설치 | `pyyaml`, `python-dateutil` |
| `pytest` | `tests/` 흐름 테스트. job 클래스, 프로세스 대상은 `tests/support/` - spawn 자식이 다시 import | `dev` extra |
