# python_toolbox

범용 Python 유틸리티 - dataclass 직렬화, 설정, 파일 입출력, 등록 검증, 작업 띄우기와 실행, 기록

## 구조

계층 셋 - `schema`, `file`, `registry` <- `config` <- `run/`. 같은 계층은 서로 모름. `run/` 안은 log <- unit <- job <- launcher.

```mermaid
graph RL
    subgraph python_toolbox
        schema["<b>schema.py</b><br/>Data_Schema"]
        registry["<b>registry.py</b><br/>Registry"]
        config["<b>config.py</b><br/>Base_Config, CONFIGS, Config_Space"]
    end
    subgraph file_pkg [file/]
        file["<b>__init__.py</b><br/>Read_from, Write_to"]
    end
    subgraph run
        log["<b>log.py</b><br/>Log_Config, Attach"]
        unit["<b>unit.py</b><br/>Unit_Config, Diff"]
        job["<b>job.py</b><br/>Job + Config, JOBS"]
        launcher["<b>launcher.py</b><br/>Launcher + Config"]
    end
    config -->|Data_Schema 상속| schema
    config -->|CONFIGS| registry
    config -->|설정 파일| file
    log -->|Config 구조 상속| config
    unit -->|Config 구조 상속| config
    unit -->|log| log
    job -->|Config 구조 상속| unit
    job -->|자기 기록 선언| log
    job -->|JOBS| registry
    job -->|기능 설정 남기기| file
    launcher -->|Config 구조 상속| unit
    launcher -->|space - meta| config
    launcher -->|JOBS| job
    launcher -->|launcher 설정 - 파일, dict| config
    launcher -->|프로세스로 띄움| job
    launcher -->|자기 기록 선언| log
```

- 설정의 목표 - 파일, argv 로 meta 를 만들고 참조로 다른 값을 가져와, 필요한 설정 하나를 지음. hydra 와 비슷한 기능
- 설정 셋 - launcher 설정, 작업 구성 설정(`Job_Config` 하위), 기능 설정(작업 구성 설정의 `meta` 아래). meta 공간은 `Config_Space` 하나 - `${...}` 는 공간 전체에서 풂
- 작업 구성 설정 클래스는 사용처가 `Job_Config` 를 상속해 그 작업의 칸(기본값, 검사)을 더함 - 설정 파일의 `config_type` 이 `CONFIGS` 에서 고름. 같은 job 에 구성이 다른 설정을 바꿔 끼움
- 작업 구성 설정에 `object_type` 없음 - meta 의 작업 이름이 곧 `JOBS` 의 등록 이름
- Launcher 는 준비와 띄우기까지 - `Run` 때 작업 구성 설정, 기능 설정을 짓고 `JOBS` 에서 작업 이름으로 job 클래스를 꺼내 띄움. 그 뒤(일, 실패 판단)는 job
- job 은 `(이름, workspace, **작업 구성 칸)` 으로 지어지고 `Run(**기능 설정)` - 결과는 `(코드, 내용)`. 기능 설정 남기기와 비교는 사용처 `Work`
- 기능 설정 묶음의 값은 설정(`config_type` 이 있는 dict)이든 단순한 값이든 됨
- 경로는 가진 쪽이 듦 - launcher 는 자기 `workspace`, job 은 `workspace`, `save_root`(저장 기본 위치)
- 읽는 자리 `workspace` 는 없으면 실패, 쓰는 자리 `save_root` 는 없으면 job `Run` 이 만들고 WARNING
- 기록은 가진 쪽이 듦 - job 기록은 job 의 선언(`config.log`, job `workspace` 아래), Launcher 기록은 띄움과 결과만(launcher `workspace` 아래)
- job 모듈 import 는 사용처 - 등록(`JOBS`, `CONFIGS`)되려면 launcher 를 짓기 전에
- 폴더는 묶는 기준이 있을 때만 - `run/` 은 한 번의 실행, `file/` 은 디스패치 하나 뒤의 포맷 처리기
- `__init__.py` 는 다시 내보낼 것이 있는 `file/` 에만 - 나머지는 namespace package, 모듈까지 적어 import

결정

- `Registry` 와 `Config_Space` 를 합치지 않음 - 담는 것(코드 / 데이터), 채워지는 때(import / 실행), 같은 key(실패 / 덮어씀)가 반대
- 이름 - `config` 가 붙은 이름은 설정 객체(`Base_Config` 하위)에만, 설정 dict 와 그 파일의 경로, 그 폴더는 `meta` 가 붙은 이름(`meta`, `meta_path`, `meta_folder`)

## 기반

| 무엇 | 종류 | 쓰는 곳 |
| --- | --- | --- |
| `Data_Schema` | 부모 - 직렬화 | 저장할 데이터 |
| `Base_Config` | 부모 - 설정. 하위 클래스는 `CONFIGS.Register_module(key)` 로 등록 | 설정 |
| `Unit_Config` | 부모 - 기록 선언, 정체성(`Hash`, `Diff`). 뺄 칸은 `__exclude_identity__` 에 더함 | 기능 설정 노드 |
| `Job_Config` | 부모 - 작업 구성 설정. 상속해 그 작업의 칸을 더하고 `CONFIGS.Register_module(config_type)` 으로 등록 | 사용처 작업의 설정 |
| `Job` | 부모 - `Work(**기능 설정)` 구현, override `Outcome`. `JOBS.Register_module(작업 이름)` 으로 등록 | 사용처 job |
| `Launcher_Config` | 부모 - 자기 칸을 더함 | 사용처 진입점의 설정 |
| `Launcher` | 부모 - `config` 타입 | 사용처 진입점 |
| `File_Process` | 부모 - 처리기, `FILE_PROCESS` 에 등록 | 새 파일 포맷 |

## Workflow

| 대상 | 목적 | 추가 의존 |
| --- | --- | --- |
| `pip install -e .` | 패키지 설치 | `pyyaml`, `python-dateutil` |
| `pytest` | `tests/` 흐름 테스트. job 클래스는 `tests/support/` - spawn 자식이 다시 import | `dev` extra |
